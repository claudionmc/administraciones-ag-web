"""Informes mensuales locales, solo lectura. Python 3.10+ y Chrome/Chromium."""
from __future__ import annotations

import argparse
import base64
import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from string import Template
import tempfile
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request

getcontext().prec = 60
ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    'clientes': 'id,nombres,apellidos,rut,activo',
    'aperturas_clientes': 'id,cliente_id,confirmada,fecha_corte,fecha_inicio_operacion,capital_vigente,intereses_pendientes,intereses_ganados_totales,saldo_neto_apertura,intereses_capitalizados_reportados',
    'lotes_apertura': 'id,apertura_id,cliente_id,orden_fifo,fecha_inicio_original,capital_vigente,tasa_anual,intereses_reportados,total_reportado',
    'desgloses_apertura': 'apertura_id,intereses_capitalizados,intereses_pagados,impuestos,cargos,intereses_netos',
    'periodos_lotes_apertura': 'lote_id,fecha_inicio_periodo',
    'inversiones': 'id,cliente_id,fecha_inicio,capital,tasa_anual,origen',
    'movimientos_inversiones': 'id,cliente_id,fecha,importe,inversion_origen_id,inversion_destino_id',
    'valorizaciones_inversiones': 'id,cliente_id,inversion_id,fecha_corte,capital,tasa_anual,dias,interes_acumulado,interes_capitalizado,interes_pendiente,total,intereses_pagados_al_reinicio,intereses_ganados_historicos',
    'retiros_capital_apertura': 'id,apertura_id,cliente_id,fecha_pago,importe',
}
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()


def month_end(period: str) -> date:
    if not re.fullmatch(r'[0-9]{6}', period):
        raise ValueError('El mes debe tener formato AAAAMM, por ejemplo 202611')
    year, month = int(period[:4]), int(period[4:])
    return date(year, month, calendar.monthrange(year, month)[1])


def amount(value) -> Decimal:
    if value is None:
        raise ValueError('Importe obligatorio ausente')
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError('Importe no finito')
    return result


def money(value) -> str:
    if value is None:
        return 'Pendiente'
    return '$ ' + format(amount(value).quantize(Decimal('1'), rounding=ROUND_HALF_UP), ',.0f').replace(',', '.')


def filename(client: dict, period: str) -> str:
    name = ' '.join(str(client.get(k) or '').strip() for k in ('nombres', 'apellidos')).strip()
    if not name:
        raise ValueError('Cliente sin nombre registrado')
    normalized = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    stem = re.sub(r'[^A-Za-z0-9]+', '_', normalized).strip('_')[:150]
    if not stem:
        raise ValueError('Nombre no utilizable para archivo')
    return f'{stem}_{period}.pdf'


def fetch_tables() -> dict:
    """Admin-only, GET only. No dotenv auto-loading and no secrets in arguments."""
    base = os.environ.get('SUPABASE_URL') or os.environ.get('NEXT_PUBLIC_SUPABASE_URL', '')
    key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_SECRET_KEY', '')
    parsed = urlparse(base)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Configure SUPABASE_URL con la URL HTTPS de su proyecto')
    if not key:
        raise ValueError('Falta SUPABASE_SERVICE_ROLE_KEY o SUPABASE_SECRET_KEY en el entorno local')
    result = {}
    for table, columns in TABLES.items():
        rows, offset = [], 0
        primary = 'apertura_id' if table == 'desgloses_apertura' else 'lote_id' if table == 'periodos_lotes_apertura' else 'id'
        while True:
            query = urlencode({'select': columns, 'order': primary, 'limit': 500, 'offset': offset})
            headers = {'apikey': key, 'Accept': 'application/json'}
            if not key.startswith('sb_secret_'):
                headers['Authorization'] = f'Bearer {key}'
            request = Request(f'{base.rstrip("/")}/rest/v1/{table}?{query}', headers=headers)
            # Redirects are deliberately disabled to avoid forwarding credentials.
            from urllib.request import HTTPRedirectHandler, build_opener
            class NoRedirect(HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    return None
            try:
                with build_opener(NoRedirect).open(request, timeout=40) as response:
                    page = json.loads(response.read(), parse_float=Decimal)
            except (HTTPError, URLError) as error:
                raise ValueError(f'No se pudo leer {table}; revise permisos, conexión y migraciones') from error
            if not isinstance(page, list):
                raise ValueError(f'Respuesta inválida para {table}')
            rows.extend(page)
            if not page:
                break
            offset += len(page)
        result[table] = rows
    return result


def report_for(data: dict, client: dict, cutoff: date) -> dict:
    own = lambda table: [r for r in data[table] if r.get('cliente_id') == client['id']]
    # Fail closed until the PDF layout and calculations support paid withdrawals.
    # Require the table in offline exports too: omission cannot mean no payments.
    if any(date.fromisoformat(r['fecha_pago']) <= cutoff for r in own('retiros_capital_apertura')):
        raise ValueError('Retiros de capital pagados: el informe mensual requiere conciliación; consulte el portal')
    openings = [r for r in own('aperturas_clientes') if r['confirmada']]
    if len(openings) > 1:
        raise ValueError('Más de una apertura confirmada')
    opening = openings[0] if openings else None
    investments = [r for r in own('inversiones') if date.fromisoformat(r['fecha_inicio']) <= cutoff]
    movements = [r for r in own('movimientos_inversiones') if date.fromisoformat(r['fecha']) <= cutoff]
    rows, notes = [], []
    breakdown = {}
    if opening:
        start_cut = date.fromisoformat(opening['fecha_corte'])
        if cutoff < start_cut:
            raise ValueError('El corte solicitado precede la apertura; no se reconstruye el pasado')
        if any(date.fromisoformat(m['fecha']) > start_cut for m in movements):
            raise ValueError('Movimientos posteriores a la apertura requieren conciliación')
        lots = sorted([r for r in own('lotes_apertura') if r['apertura_id'] == opening['id']], key=lambda r: r['orden_fifo'])
        if not lots or sum((amount(r['capital_vigente']) for r in lots), Decimal(0)) != amount(opening['capital_vigente']):
            raise ValueError('El capital de los lotes no concilia con la apertura')
        breakdown = next((r for r in data['desgloses_apertura'] if r['apertura_id'] == opening['id']), {})
        periods = {r['lote_id']: r['fecha_inicio_periodo'] for r in data['periodos_lotes_apertura']}
        increment = Decimal(0)
        for lot in lots:
            days = max(0, (cutoff - date.fromisoformat(opening['fecha_inicio_operacion'])).days)
            extra = (amount(lot['capital_vigente']) * amount(lot['tasa_anual']) * days / 365).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            increment += extra
            base = lot.get('intereses_reportados')
            interest = amount(base) + extra if base is not None else None
            start = periods.get(lot['id'])
            rows.append({'capital': lot['capital_vigente'], 'rate': lot['tasa_anual'], 'start': start,
                         'days': (cutoff - date.fromisoformat(start)).days if start else None,
                         'interest': interest, 'total': (amount(lot['total_reportado']) + extra if lot.get('total_reportado') is not None else None)})
        capital = amount(opening['capital_vigente'])
        for inv in investments:
            if date.fromisoformat(inv['fecha_inicio']) <= start_cut:
                continue  # Already represented by the confirmed opening.
            if inv['origen'] != 'aporte':
                raise ValueError('Capitalización posterior requiere conciliación')
            row = investment_row(inv, cutoff)
            rows.append(row)
            capital += amount(inv['capital'])
            increment += row['interest']
        earned = amount(opening['intereses_ganados_totales']) + increment
        pending = amount(opening['intereses_pendientes']) + increment
        balance = amount(opening['saldo_neto_apertura']) + increment + capital - amount(opening['capital_vigente'])
        if cutoff != start_cut:
            notes.append('Proyección al corte: apertura confirmada más interés simple ACT/365; no es un cierre guardado.')
        else:
            notes.append('Resumen de apertura confirmada; se conservan los importes documentales y sus redondeos.')
        if any(r['interest'] is None or r['start'] is None for r in rows):
            notes.append('Pendiente: falta respaldo del interés o inicio del período por lote; no se infieren importes ni fechas.')
        notes.append('Los totales del resumen prevalecen sobre la suma del detalle documental redondeado.')
        capitalized = breakdown.get('intereses_capitalizados')
        if capitalized is None:
            capitalized = opening.get('intereses_capitalizados_reportados')
        paid = breakdown.get('intereses_pagados')
    else:
        if not investments:
            raise ValueError('Sin apertura confirmada ni inversiones al corte')
        snapshots = {r['inversion_id']: r for r in own('valorizaciones_inversiones') if r['fecha_corte'] == cutoff.isoformat()}
        if any(inv['id'] not in snapshots for inv in investments):
            raise ValueError('Falta cierre guardado al mes solicitado; no se presupone historial de pagos')
        for inv in investments:
            snap = snapshots[inv['id']]
            rows.append({'capital': snap['capital'], 'rate': snap['tasa_anual'], 'start': inv['fecha_inicio'],
                         'days': snap['dias'], 'interest': snap['interes_acumulado'], 'total': snap['total']})
        snaps = [snapshots[i['id']] for i in investments]
        capital = sum((amount(s['capital']) for s in snaps), Decimal(0))
        pending = sum((amount(s['interes_pendiente']) for s in snaps), Decimal(0))
        balance = sum((amount(s['total']) for s in snaps), Decimal(0))
        earned = (sum((amount(s['intereses_ganados_historicos']) for s in snaps), Decimal(0))
                  if all(s.get('intereses_ganados_historicos') is not None for s in snaps) else None)
        paid = (sum((amount(s['intereses_pagados_al_reinicio']) for s in snaps), Decimal(0))
                if all(s.get('intereses_pagados_al_reinicio') is not None for s in snaps) else None)
        capitalized = sum((amount(s['interes_capitalizado']) for s in snaps), Decimal(0))
        notes.append('Cierres guardados al corte. Los pagos anteriores al reinicio no se descuentan nuevamente.')
    tax = breakdown.get('impuestos')
    net = earned - amount(tax) - amount(capitalized) if earned is not None and tax is not None and capitalized is not None else None
    return dict(client=client, cutoff=cutoff, rows=rows, capital=capital, earned=earned, pending=pending,
                balance=balance, capitalized=capitalized, paid=paid, tax=tax, net=net, notes=notes)


def investment_row(inv: dict, cutoff: date) -> dict:
    days = (cutoff - date.fromisoformat(inv['fecha_inicio'])).days
    capital, rate = amount(inv['capital']), amount(inv['tasa_anual'])
    interest = (capital * rate * days / 365).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return dict(capital=capital, rate=rate, start=inv['fecha_inicio'], days=days, interest=interest, total=capital + interest)


def brand_logo_html() -> str:
    """Embed the same original asset and crop used by the site's BrandLogo."""
    logo = json.loads((ROOT / 'src/lib/brand-logo.json').read_text(encoding='utf-8'))
    public = (ROOT / 'public').resolve()
    asset = (public / logo['src'].lstrip('/')).resolve()
    if public not in asset.parents:
        raise ValueError('El logo debe ser un recurso local dentro de public')
    mime = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml'}.get(asset.suffix.lower())
    if mime is None:
        raise ValueError('Formato del logo no compatible')
    crop = logo['crops']['navy']
    width, height = amount(crop['width']), amount(crop['height'])
    if width <= 0 or height <= 0:
        raise ValueError('Dimensiones de logo inválidas')
    image_width = amount(logo['width']) / width * 100
    left, top = -amount(crop['x']) / width * 100, -amount(crop['y']) / height * 100
    source = base64.b64encode(asset.read_bytes()).decode('ascii')
    return (f'<span class="brand-logo" style="aspect-ratio:{width}/{height}">'
            f'<img src="data:{mime};base64,{source}" alt="Administraciones AG SpA" '
            f'width="{int(logo["width"])}" height="{int(logo["height"])}" '
            f'style="width:{image_width}%;left:{left}%;top:{top}%"></span>')


def brand_colors_css() -> str:
    """Reuse the site's root design tokens without requiring a Tailwind build."""
    stylesheet = (ROOT / 'src/app/globals.css').read_text(encoding='utf-8')
    root = re.search(r':root\s*\{([^}]+)\}', stylesheet)
    if root is None:
        raise ValueError('No se encontraron los colores corporativos en globals.css')
    # Only hex color variables are imported; never copy Tailwind or runtime CSS.
    colors = re.findall(r'(--[a-z0-9-]+)\s*:\s*(#[a-fA-F0-9]{6})\s*;', root[1])
    required = {'--color-primary', '--color-primary-hover', '--color-text', '--color-text-muted',
                '--color-surface', '--color-border', '--color-surface-muted', '--color-on-dark',
                '--palette-neutral-800', '--palette-neutral-400'}
    if not required.issubset({name for name, _ in colors}):
        raise ValueError('Faltan colores corporativos requeridos en globals.css')
    return ':root{' + ''.join(f'{name}:{value};' for name, value in colors) + '}'


def font_face_css(font: Path | None) -> str:
    if font is None:
        return ''
    mime = {'.ttf': 'font/ttf', '.otf': 'font/otf', '.woff': 'font/woff', '.woff2': 'font/woff2'}.get(font.suffix.lower())
    if mime is None:
        raise ValueError('Use una fuente Inter local TTF, OTF, WOFF o WOFF2')
    source = base64.b64encode(font.read_bytes()).decode('ascii')
    return f'@font-face {{font-family:Inter;src:url("data:{mime};base64,{source}");font-weight:400 600}}'


def html_report(report: dict, scale: float = 1, font: Path | None = None) -> str:
    e = lambda value: escape(str(value), quote=True)
    client, cutoff = report['client'], report['cutoff']
    name = ' '.join(str(client.get(k) or '') for k in ('nombres', 'apellidos')).strip()
    dense = len(report['rows']) > 20
    body = []
    for row in report['rows']:
        rate = format(amount(row['rate']) * 100, '.4f').rstrip('0').rstrip('.').replace('.', ',') + ' %'
        start = date.fromisoformat(row['start']).strftime('%d/%m/%Y') if row['start'] else 'Pendiente'
        values = [money(row['capital']), rate, start, row['days'] if row['days'] is not None else '—', money(row['interest']), money(row['total'])]
        body.append('<tr>' + ''.join(f'<td>{e(v)}</td>' for v in values) + '</tr>')
    labels = [('Total ganados', 'earned'), ('Capitalizados', 'capitalized'), ('Impuestos', 'tax'), ('Netos de impuestos y capitalización', 'net')]
    if report['paid'] is not None and amount(report['paid']) > 0:
        labels += [('Pagados', 'paid')]
    labels += [('Intereses pendientes', 'pending')]
    summary = ''.join(f'<tr class="{ "emphasis" if key in ("earned", "pending") else "" }"><th scope="row">{e(label)}</th><td>{e(money(report[key]))}</td></tr>' for label, key in labels)
    face = font_face_css(font)
    metrics = ''.join(f'<div class="metric"><dt>{e(label)}</dt><dd>{e(money(report.get(key)))}</dd></div>' for label, key in [('Saldo mes anterior', 'previous_balance'), ('Capital vigente', 'capital'), ('Intereses pendientes', 'pending')])
    # Keep notes alongside the breakdown: long statements retain all detail rows.
    notes = ''.join('<p>' + e(n) + '</p>' for n in report['notes'])
    template = (ROOT / 'scripts/templates/monthly-statement.html').read_text(encoding='utf-8')
    return Template(template).substitute({
        'client_name': e(name),
        'period': format(cutoff, '%Y%m'),
        'font_face': face,
        'scale': scale,
        'header_top': 8 if dense else 14,
        'header_bottom': 8 if dense else 16,
        'identity_margin': 8 if dense else 21,
        'overview_padding': 8 if dense else 18,
        'balance_size': 18 if dense else 23,
        'metric_padding': 6 if dense else 12,
        'section_margin': 9 if dense else 23,
        'table_heading_padding': 5 if dense else 8,
        'table_cell_padding': 0 if dense else 7,
        'notes_leading': 1.25 if dense else 1.45,
        'breakdown_padding': 4 if dense else 6,
        'footer_margin': 13 if dense else 22,
        'month_name': MONTHS[cutoff.month - 1].capitalize(),
        'year': cutoff.year,
        'rut': e(client.get('rut') or 'Información pendiente'),
        'balance': e(money(report['balance'])),
        'cutoff_date': format(cutoff, '%d/%m/%Y'),
        'metrics': metrics,
        'detail_rows': ''.join(body),
        'notes': notes,
        'interest_rows': summary,
        'brand_logo': brand_logo_html(),
        'brand_colors': brand_colors_css(),
    })



def chrome_path(explicit: str | None) -> str:
    candidates = [explicit, os.environ.get('CHROME_PATH'), shutil.which('google-chrome'), shutil.which('chromium'),
                  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                  str(Path(os.environ.get('PROGRAMFILES', 'C:/Program Files')) / 'Google/Chrome/Application/chrome.exe')]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise ValueError('No se encontró Chrome/Chromium; indique --chrome RUTA')


def render_pdf(report: dict, browser: str, work: Path, font: Path | None = None) -> bytes:
    source, target = work / 'informe.html', work / 'informe.pdf'
    for scale in (1, .95, .9, .85, .8):
        source.write_text(html_report(report, scale, font), encoding='utf-8')
        target.unlink(missing_ok=True)
        result = subprocess.run([browser, '--headless', '--disable-gpu', '--disable-background-networking',
            '--no-pdf-header-footer', '--allow-file-access-from-files', f'--user-data-dir={work / "profile"}',
            f'--print-to-pdf={target}', source.as_uri()], capture_output=True, timeout=60)
        if result.returncode or not target.is_file():
            raise ValueError('Chrome no pudo generar el PDF')
        content = target.read_bytes()
        if content.startswith(b'%PDF-') and len(re.findall(rb'/Type\s*/Page\b', content)) == 1:
            return content
    raise ValueError('El detalle excede una página legible; requiere ajustar la plantilla, sin omitir filas')


def private_destination(path: Path) -> Path:
    path = path.expanduser().resolve()
    if path == ROOT or ROOT in path.parents:
        raise ValueError('Guarde informes y datos personales fuera del repositorio')
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mes', help='AAAAMM, por ejemplo 202611')
    parser.add_argument('--output', type=Path, required=True, help='Carpeta privada fuera del repositorio')
    parser.add_argument('--input', type=Path, help='Exportación JSON privada de tablas; sin conexión remota')
    parser.add_argument('--active-only', action='store_true', help='Limitar a cuentas activas; por defecto incluye todos los clientes')
    parser.add_argument('--chrome', help='Ejecutable Chrome/Chromium')
    parser.add_argument('--keep-html', action='store_true', help='Guardar también el HTML autónomo usado para generar cada PDF')
    parser.add_argument('--font', type=Path, help='Fuente Inter local TTF/WOFF2; sin descargas externas')
    args = parser.parse_args()
    try:
        cutoff = month_end(args.mes)
        destination = private_destination(args.output)
        browser = chrome_path(args.chrome)
        font = args.font.expanduser().resolve() if args.font else None
        if font and not font.is_file():
            raise ValueError('No se encontró la fuente local')
        if args.input:
            source = private_destination(args.input)
            data = json.loads(source.read_text(encoding='utf-8'), parse_float=Decimal)
        else:
            data = fetch_tables()
        for table in TABLES:
            if not isinstance(data.get(table), list):
                raise ValueError(f'Falta la tabla {table} en los datos')
        clients = [c for c in data['clientes'] if not args.active_only or c['activo']]
        if not clients:
            raise ValueError('No hay clientes seleccionados')
        destination.mkdir(parents=True, exist_ok=True, mode=0o700)
        failures, generated, seen = [], 0, set()
        # Reserve names before writing, including collisions after accent normalization.
        names = []
        for client in clients:
            try:
                names.append(filename(client, args.mes))
            except ValueError:
                names.append(None)
        duplicates = {n.casefold() for n in names if n and sum(x is not None and x.casefold() == n.casefold() for x in names) > 1}
        with tempfile.TemporaryDirectory(prefix='ag-informes-') as folder:
            work = Path(folder)
            for index, (client, name) in enumerate(zip(clients, names)):
                try:
                    if name is None:
                        raise ValueError('Complete el nombre y apellido del cliente antes de generar su informe')
                    if name.casefold() in duplicates or name.casefold() in seen:
                        raise ValueError('Nombre de archivo duplicado; complete nombres y apellidos')
                    seen.add(name.casefold())
                    target = destination / name
                    html_target = target.with_suffix('.html')
                    if target.exists() or (args.keep_html and html_target.exists()):
                        raise ValueError('El archivo ya existe; no se sobrescribe')
                    report = report_for(data, client, cutoff)
                    previous = cutoff.replace(day=1) - timedelta(days=1)
                    try:
                        report['previous_balance'] = report_for(data, client, previous)['balance']
                    except ValueError:
                        report['previous_balance'] = None
                    item_work = work / str(index)
                    item_work.mkdir()
                    pdf = render_pdf(report, browser, item_work, font)
                    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    with os.fdopen(descriptor, 'wb') as stream:
                        stream.write(pdf)
                    if args.keep_html:
                        descriptor = os.open(html_target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
                            stream.write((item_work / 'informe.html').read_text(encoding='utf-8'))
                    generated += 1
                except (ValueError, OSError, KeyError, ArithmeticError, subprocess.TimeoutExpired) as error:
                    failures.append({'archivo': name, 'cliente_id': client['id'], 'motivo': str(error) if isinstance(error, ValueError) else 'Error de datos o generación; revisar registros'})
        manifest = destination / f'resultado_{args.mes}.json'
        # Unique audit log, never overwrite an earlier batch.
        with tempfile.NamedTemporaryFile(mode='w', prefix=manifest.stem + '_', suffix='.json', dir=destination, delete=False, encoding='utf-8') as stream:
            json.dump({'mes': args.mes, 'seleccionados': len(clients), 'generados': generated, 'errores': failures}, stream, ensure_ascii=False, indent=2)
        print(f'Generados: {generated}/{len(clients)}. Incidencias: {len(failures)}. Detalle privado: {stream.name}')
        return 1 if failures else 0
    except (ValueError, OSError, KeyError, ArithmeticError) as error:
        print(str(error) if isinstance(error, ValueError) else 'No fue posible leer los datos o el destino', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
