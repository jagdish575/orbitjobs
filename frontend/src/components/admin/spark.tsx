/** A small line for a daily series. The label and total are read out; the line is decoration. */
export function Spark({ label, values, height = 40 }: { label: string; values: number[]; height?: number }) {
  const width = 240;
  const max = Math.max(1, ...values);
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const points = values.map((v, i) => `${(i * step).toFixed(1)},${(height - 2 - (v / max) * (height - 4)).toFixed(1)}`).join(" ");
  const total = values.reduce((a, b) => a + b, 0);
  return (
    <svg role="img" aria-label={`${label}: total ${total}`} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" className="h-10 w-full">
      <polyline points={points} fill="none" className="stroke-electric" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
