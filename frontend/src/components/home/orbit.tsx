import type { Category } from "@/lib/types";

type Satellite = { label: string; count: number };

/**
 * Three tilted rings with the busiest categories as satellites. Rings rotate slowly; labels
 * counter-rotate so they stay upright. Purely decorative for assistive tech: the same data is
 * in the categories section below.
 */
export function Orbit({ satellites, centerLabel }: { satellites: Satellite[]; centerLabel: string }) {
  const rings = [
    { rx: 104, ry: 104, duration: "150s", reverse: false },
    { rx: 160, ry: 160, duration: "210s", reverse: true },
    { rx: 214, ry: 214, duration: "280s", reverse: false },
  ];
  const perRing = [2, 3, 3];
  // Labels sit above their dot; the inner ring keeps shorter names clear of the core.

  let index = 0;

  return (
    <div className="relative mx-auto aspect-square w-full max-w-[460px]" aria-hidden>
      <svg viewBox="-230 -230 460 460" className="absolute inset-0 size-full overflow-visible">
        <defs>
          <radialGradient id="core" cx="50%" cy="45%" r="60%">
            <stop offset="0%" stopColor="#4F80FF" />
            <stop offset="100%" stopColor="#2563FF" />
          </radialGradient>
        </defs>
        {rings.map((ring, r) => {
          const items = satellites.slice(index, index + perRing[r]);
          index += perRing[r];
          return (
            <g key={r} className="orbit-ring" data-reverse={ring.reverse || undefined} style={{ ["--orbit-duration" as string]: ring.duration }}>
              <circle r={ring.rx} fill="none" stroke="rgb(255 255 255 / 0.14)" strokeWidth="1" strokeDasharray={r === 1 ? "2 6" : undefined} />
              {items.map((item, i) => {
                const angle = ((360 / items.length) * i + r * 40) * (Math.PI / 180);
                const x = Math.cos(angle) * ring.rx;
                const y = Math.sin(angle) * ring.ry;
                return (
                  <g key={item.label} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)})`}>
                    <g className="orbit-counter" style={{ ["--orbit-duration" as string]: ring.duration }}>
                      <circle r="5" fill={item.count > 0 ? "#7C5CFF" : "rgb(255 255 255 / 0.5)"} />
                      <text y="-12" textAnchor="middle" className="fill-white/85 text-[12px] font-medium">{item.label}</text>
                      {item.count > 0 && <text y="20" textAnchor="middle" className="fill-white/55 text-[11px] tabular">{item.count}</text>}
                    </g>
                  </g>
                );
              })}
            </g>
          );
        })}
        <circle r="50" fill="url(#core)" />
      </svg>
      <p className="absolute inset-0 m-auto grid size-[100px] place-items-center px-2 text-center text-[11px] font-medium leading-tight text-white">
        {centerLabel}
      </p>
    </div>
  );
}

export function orbitSatellites(categories: Category[], label: (slug: string) => string): Satellite[] {
  const top = [...categories]
    .sort((a, b) => b.active_jobs - a.active_jobs || a.slug.localeCompare(b.slug))
    .filter((c) => c.slug !== "other")
    .slice(0, 8)
    .map((c) => ({ label: label(c.slug), count: c.active_jobs }));
  // Shortest two names go on the inner ring, nearest the core.
  const inner = [...top].sort((a, b) => a.label.length - b.label.length).slice(0, 2);
  return [...inner, ...top.filter((s) => !inner.includes(s))];
}
