"""Synthetic data only; no remote access."""
import importlib.util
from pathlib import Path
import unittest
import base64
import json
import tempfile
from unittest.mock import patch
from datetime import date
from decimal import Decimal

spec = importlib.util.spec_from_file_location('statements', Path(__file__).parents[1] / 'scripts/generate_statements.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixture():
    data = {table: [] for table in m.TABLES}
    data['clientes'] = [dict(id='c1', nombres='Persona', apellidos='Ejemplo', rut=None, activo=True)]
    data['aperturas_clientes'] = [dict(id='a1', cliente_id='c1', confirmada=True, fecha_corte='2026-09-30', fecha_inicio_operacion='2026-10-01', capital_vigente='1000000', intereses_pendientes='7000', intereses_ganados_totales='12000', saldo_neto_apertura='1007000', intereses_capitalizados_reportados=None)]
    data['lotes_apertura'] = [dict(id='l1', apertura_id='a1', cliente_id='c1', orden_fifo=1, fecha_inicio_original='2025-01-01', capital_vigente='1000000', tasa_anual='0.1', intereses_reportados='7000', total_reportado='1007000')]
    return data


class StatementTests(unittest.TestCase):
    def test_paid_principal_withdrawal_blocks_inaccurate_pdf(self):
        d = fixture()
        d['retiros_capital_apertura'] = [dict(cliente_id='c1', fecha_pago='2026-10-16', importe='500000')]
        with self.assertRaisesRegex(ValueError, 'Retiros de capital pagados'):
            m.report_for(d, d['clientes'][0], date(2026, 11, 30))
        self.assertEqual(m.report_for(d, d['clientes'][0], date(2026, 9, 30))['capital'], Decimal('1000000'))

    def test_other_clients_withdrawals_do_not_block_pdf(self):
        d = fixture()
        d['retiros_capital_apertura'] = [dict(cliente_id='other', fecha_pago='2026-10-16', importe='500000')]
        self.assertEqual(m.report_for(d, d['clientes'][0], date(2026, 11, 30))['capital'], Decimal('1000000'))

    def test_mismatched_opening_capital_blocks(self):
        d = fixture()
        d['lotes_apertura'][0]['capital_vigente'] = '999999'
        with self.assertRaises(ValueError):
            m.report_for(d, d['clientes'][0], date(2026, 11, 30))

    def test_new_deposit_only_accrues_since_its_start(self):
        d = fixture()
        d['inversiones'] = [dict(id='i1', cliente_id='c1', fecha_inicio='2026-11-30', capital='5000', tasa_anual='.1', origen='aporte')]
        r = m.report_for(d, d['clientes'][0], date(2026, 11, 30))
        self.assertEqual(r['capital'], Decimal('1005000'))
        self.assertEqual(r['rows'][-1]['interest'], Decimal('0'))

    def test_saved_closing_with_unknown_history(self):
        d = fixture()
        d['aperturas_clientes'] = []
        d['inversiones'] = [dict(id='i1', cliente_id='c1', fecha_inicio='2026-01-01')]
        d['valorizaciones_inversiones'] = [dict(inversion_id='i1', cliente_id='c1', fecha_corte='2026-11-30', capital='1000', tasa_anual='.1', dias=333, interes_acumulado='91', interes_capitalizado='0', interes_pendiente='91', total='1091')]
        r = m.report_for(d, d['clientes'][0], date(2026, 11, 30))
        self.assertIsNone(r['earned'])
        self.assertIsNone(r['paid'])
        self.assertEqual(r['balance'], Decimal('1091'))

    def test_shared_web_brand_updates_new_html(self):
        d = fixture()
        report = m.report_for(d, d['clientes'][0], date(2026, 11, 30))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for relative in ['src/lib', 'src/app', 'public/images', 'scripts/templates']:
                (root / relative).mkdir(parents=True)
            for relative in ['src/app/globals.css', 'scripts/templates/monthly-statement.html']:
                (root / relative).write_text((m.ROOT / relative).read_text())
            config = dict(src='/images/logo.svg', width=100, height=20,
                          crops=dict(navy=dict(x=0, y=0, width=100, height=20)))
            (root / 'src/lib/brand-logo.json').write_text(json.dumps(config))
            asset = root / 'public/images/logo.svg'
            asset.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="20"></svg>')
            with patch.object(m, 'ROOT', root):
                first = m.html_report(report)
                self.assertIn(base64.b64encode(asset.read_bytes()).decode(), first)
                asset.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="20"><title>Actualizado</title></svg>')
                css = root / 'src/app/globals.css'
                css.write_text(css.read_text().replace('#05132a', '#112233'))
                second = m.html_report(report)
                self.assertNotEqual(first, second)
                self.assertIn(base64.b64encode(asset.read_bytes()).decode(), second)
                self.assertIn('--color-primary:#112233;', second)
                self.assertNotIn('${', second)
                self.assertNotIn('src="/images/', second)

    def test_month_end(self):
        self.assertEqual(m.month_end('202402'), date(2024, 2, 29))
        self.assertEqual(m.month_end('202701'), date(2027, 1, 31))
        for value in ['202613', '20261', '000001', '2026-11']:
            with self.assertRaises(ValueError):
                m.month_end(value)

    def test_history_not_recomputed_or_paid_twice(self):
        d = fixture()
        d['desgloses_apertura'] = [dict(apertura_id='a1', intereses_pagados='5000', intereses_capitalizados=None, impuestos=None)]
        r = m.report_for(d, d['clientes'][0], date(2026, 11, 30))
        extra = Decimal('1000000') * Decimal('.1') * 60 / 365
        extra = extra.quantize(Decimal(1), rounding=m.ROUND_HALF_UP)
        self.assertEqual(r['balance'], Decimal('1007000') + extra)
        self.assertEqual(r['earned'], Decimal('12000') + extra)
        self.assertEqual(r['pending'], Decimal('7000') + extra)
        self.assertIsNone(r['net'])
        self.assertIsNone(r['rows'][0]['start'])

    def test_exact_opening(self):
        d = fixture()
        r = m.report_for(d, d['clientes'][0], date(2026, 9, 30))
        self.assertEqual(r['balance'], Decimal('1007000'))
        with self.assertRaises(ValueError):
            m.report_for(d, d['clientes'][0], date(2026, 8, 31))

    def test_unreconciled_movement_blocks(self):
        d = fixture()
        d['movimientos_inversiones'] = [dict(cliente_id='c1', fecha='2026-10-10')]
        with self.assertRaises(ValueError):
            m.report_for(d, d['clientes'][0], date(2026, 11, 30))

    def test_future_deposit_and_other_clients_excluded(self):
        d = fixture()
        d['inversiones'] = [dict(id='i1', cliente_id='c1', fecha_inicio='2027-01-01'), dict(id='i2', cliente_id='other', fecha_inicio='2026-01-01')]
        self.assertEqual(m.report_for(d, d['clientes'][0], date(2026, 11, 30))['capital'], Decimal('1000000'))

    def test_deposit_already_in_opening_not_counted_twice(self):
        d = fixture()
        d['inversiones'] = [dict(id='i1', cliente_id='c1', fecha_inicio='2025-01-01')]
        self.assertEqual(len(m.report_for(d, d['clientes'][0], date(2026, 11, 30))['rows']), 1)

    def test_filename_and_escape(self):
        self.assertEqual(m.filename(dict(nombres='Daniela', apellidos='Rosales'), '202611'), 'Daniela_Rosales_202611.pdf')
        d = fixture()
        d['clientes'][0]['nombres'] = '<script>alert(1)</script>'
        html = m.html_report(m.report_for(d, d['clientes'][0], date(2026, 11, 30)))
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)

    def test_output_outside_repo(self):
        with self.assertRaises(ValueError):
            m.private_destination(m.ROOT / 'private')

    def test_rounding_per_lot(self):
        row = m.investment_row(dict(capital='365', tasa_anual='0.5', fecha_inicio='2026-11-29'), date(2026, 11, 30))
        self.assertEqual(row['interest'], Decimal('1'))
        self.assertEqual(m.money('1234567.5'), '$ 1.234.568')

    def test_no_opening_requires_saved_closings(self):
        d = fixture()
        d['aperturas_clientes'] = []
        d['inversiones'] = [dict(id='i1', cliente_id='c1', fecha_inicio='2026-01-01')]
        with self.assertRaises(ValueError):
            m.report_for(d, d['clientes'][0], date(2026, 11, 30))


if __name__ == '__main__':
    unittest.main()
