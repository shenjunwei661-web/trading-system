interface Props {
  value: number | undefined | null;
  prefix?: string;
  suffix?: string;
  decimals?: number;
  colored?: boolean;
}

export default function PriceText({ value, prefix = '', suffix = '', decimals = 2, colored = true }: Props) {
  if (value == null) return <span className="text-gray-500">-</span>;
  const isPositive = value >= 0;
  const colorClass = colored
    ? isPositive ? 'text-accent-green' : 'text-accent-red'
    : 'text-primary';
  return (
    <span className={`tabular-nums ${colorClass}`}>
      {prefix}{isPositive && colored ? '+' : ''}{value.toFixed(decimals)}{suffix}
    </span>
  );
}
