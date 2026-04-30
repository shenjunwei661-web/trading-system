import { useEffect, useRef } from 'react';
import { createChart, ColorType, HistogramSeriesPartialOptions } from 'lightweight-charts';
import type { OrderBookLevel } from '../../types';

interface Props {
  bids: OrderBookLevel[];
  asks: OrderBookLevel[];
  height?: number;
}

export default function OrderBookChart({ bids, asks, height = 250 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const isDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const bgColor = isDark ? '#1a1b2e' : '#ffffff';
    const textColor = isDark ? '#9ca3af' : '#86868b';
    const gridColor = isDark ? '#2a2b3e' : '#e5e5e7';

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: bgColor },
        textColor,
      },
      grid: {
        vertLines: { color: gridColor },
        horzLines: { color: gridColor },
      },
      width: containerRef.current.clientWidth,
      height,
    });

    const bidSeries = chart.addHistogramSeries({
      color: '#00c85344',
      priceFormat: { type: 'volume' },
    } as HistogramSeriesPartialOptions);

    const askSeries = chart.addHistogramSeries({
      color: '#ff174444',
      priceFormat: { type: 'volume' },
    } as HistogramSeriesPartialOptions);

    // Format data for histogram
    const bidData = bids.slice(0, 20).map((b) => ({
      time: b.price as any,
      value: b.amount,
      color: '#00c85388',
    }));
    const askData = asks.slice(0, 20).map((a) => ({
      time: a.price as any,
      value: a.amount,
      color: '#ff174488',
    }));

    bidSeries.setData(bidData);
    askSeries.setData(askData);

    chart.timeScale().fitContent();

    const handleResize = () => {
      if (containerRef.current) {
        chart.applyOptions({ width: containerRef.current.clientWidth });
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [bids, asks, height]);

  return (
    <div className="card">
      <div className="card-header">订单簿深度</div>
      <div ref={containerRef} />
    </div>
  );
}
