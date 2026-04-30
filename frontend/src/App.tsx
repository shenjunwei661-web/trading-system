import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import AppLayout from './components/Layout/AppLayout';
import Dashboard from './pages/Dashboard';
import TradingComponent from './pages/Trading';
import StrategyLab from './pages/StrategyLab';
import Intelligence from './pages/Intelligence';
import Portfolio from './pages/Portfolio';
import Agents from './pages/Agents';
import Settings from './pages/Settings';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 10000,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/trading" element={<TradingComponent />} />
            <Route path="/strategy" element={<StrategyLab />} />
            <Route path="/intelligence" element={<Intelligence />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
