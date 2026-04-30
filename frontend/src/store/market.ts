import { create } from 'zustand';
import type { Ticker, Kline, Position, Balance, PortfolioSummary } from '../types';

interface MarketStore {
  // Ticker data
  tickers: Record<string, Ticker>;
  setTicker: (symbol: string, data: Ticker) => void;
  setTickers: (data: Ticker[]) => void;

  // Selected symbol
  selectedSymbol: string;
  setSelectedSymbol: (s: string) => void;

  // Klines
  klines: Record<string, Kline[]>;
  setKlines: (symbol: string, data: Kline[]) => void;

  // Positions
  positions: Position[];
  setPositions: (data: Position[]) => void;

  // Balance
  balance: Balance | null;
  setBalance: (data: Balance) => void;

  // Summary
  summary: PortfolioSummary | null;
  setSummary: (data: PortfolioSummary) => void;

  // System status
  existingStatus: any;
  setExistingStatus: (data: any) => void;
}

export const useMarketStore = create<MarketStore>((set) => ({
  tickers: {},
  setTicker: (symbol, data) =>
    set((state) => ({ tickers: { ...state.tickers, [symbol]: data } })),
  setTickers: (data) => {
    const map: Record<string, Ticker> = {};
    data.forEach((t) => { if (t.symbol) map[t.symbol] = t; });
    set({ tickers: map });
  },

  selectedSymbol: 'BTC/USDT',
  setSelectedSymbol: (s) => set({ selectedSymbol: s }),

  klines: {},
  setKlines: (symbol, data) =>
    set((state) => ({ klines: { ...state.klines, [symbol]: data } })),

  positions: [],
  setPositions: (data) => set({ positions: data }),

  balance: null,
  setBalance: (data) => set({ balance: data }),

  summary: null,
  setSummary: (data) => set({ summary: data }),

  existingStatus: null,
  setExistingStatus: (data) => set({ existingStatus: data }),
}));
