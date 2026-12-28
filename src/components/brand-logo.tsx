import Image from "next/image";
import logo from "@/lib/brand-logo.json";
import { COMPANY } from "@/lib/constants";

/** Displays the original horizontal mark from the supplied brand sheet. */
export function BrandLogo({ preload = false, variant = "navy" }: { preload?: boolean; variant?: "navy" | "white" }) {
  const crop = logo.crops[variant];
  return (
    <span
      className="relative block w-full overflow-hidden"
      style={{ aspectRatio: `${crop.width} / ${crop.height}` }}
    >
      <Image
        src={logo.src}
        alt={COMPANY.name}
        width={logo.width}
        height={logo.height}
        preload={preload}
        sizes="(max-width: 640px) 470px, 555px"
        className="absolute block h-auto max-w-none"
        style={{
          width: `${(logo.width / crop.width) * 100}%`,
          left: `${(-crop.x / crop.width) * 100}%`,
          top: `${(-crop.y / crop.height) * 100}%`,
        }}
      />
    </span>
  );
}
