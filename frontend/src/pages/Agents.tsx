import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Bot, Activity, FileText, RefreshCw } from 'lucide-react';
import { agents as agentsApi } from '../services/api';
import Loading from '../components/Common/Loading';
import { createLogsWs } from '../services/ws';

const AGENT_NAMES: Record<string, string> = {
  agent_analyst: '市场分析',
  agent_risk: '风险评估',
  agent_strategy: '策略优化',
  agent_ops: '系统运维',
  agent_intel: '宏观情报',
};

export default function Agents() {
  const [logs, setLogs] = useState<string[]>([]);
  const [showReport, setShowReport] = useState<string | null>(null);

  const { data: statusData, isLoading: statusLoading } = useQuery({
    queryKey: ['agent-status'],
    queryFn: () => agentsApi.getStatus(),
    refetchInterval: 30000,
  });

  const { data: logsData, isLoading: logsLoading } = useQuery({
    queryKey: ['agent-logs'],
    queryFn: () => agentsApi.getLogs(30),
    refetchInterval: 15000,
  });

  // WebSocket log streaming
  useEffect(() => {
    const ws = createLogsWs();
    ws.on('log', (data: any) => {
      if (Array.isArray(data)) {
        setLogs((prev) => [...prev, ...data].slice(-100));
      }
    });
    return () => ws.disconnect();
  }, []);

  useEffect(() => {
    if (logsData?.logs) {
      setLogs(logsData.logs);
    }
  }, [logsData]);

  const reports: Record<string, { preview?: string }> = statusData?.latest_reports ?? {};

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Bot size={24} className="text-accent-blue" />
          <h1 className="text-2xl font-bold">Agent 监控</h1>
        </div>
        <div className="flex items-center gap-2 text-sm text-gray-500">
          <span className="w-2 h-2 bg-accent-green rounded-full animate-pulse" />
          系统运行中
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {(statusData?.agents ?? []).map((agent: string) => {
          const agentKey = Object.keys(AGENT_NAMES).find((k) => agent.includes(k));
          const displayName = AGENT_NAMES[agentKey ?? ''] || agent;
          const latestReport = Object.entries(reports).find(([k]) => k.includes(agent));
          return (
            <div key={agent} className="card">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Activity size={16} className="text-accent-green" />
                  <span className="font-medium">{displayName}</span>
                </div>
                {latestReport && (
                  <button
                    onClick={() => setShowReport(latestReport[1]?.preview || null)}
                    className="text-accent-blue hover:text-blue-400"
                  >
                    <FileText size={14} />
                  </button>
                )}
              </div>
              <div className="text-xs text-gray-500">
                {latestReport ? '最近运行: 有报告' : '等待运行...'}
              </div>
            </div>
          );
        })}
      </div>

      {/* Log Viewer */}
      <div className="card">
        <div className="card-header flex items-center justify-between">
          <span>系统日志</span>
          <button onClick={() => agentsApi.getLogs(30).then((d) => setLogs(d.logs ?? []))} className="text-accent-blue hover:text-blue-400">
            <RefreshCw size={14} />
          </button>
        </div>
        <div className="bg-black/40 rounded-lg p-3 font-mono text-xs h-80 overflow-y-auto">
          {logs.length === 0 ? (
            <div className="text-gray-600 text-center py-8">等待日志...</div>
          ) : (
            logs.map((line, i) => (
              <div key={i} className="text-gray-400 hover:text-gray-300">
                <span className="text-gray-600 mr-2">{i + 1}</span>
                {line}
              </div>
            ))
          )}
        </div>
      </div>

      {/* Report Modal */}
      {showReport && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50" onClick={() => setShowReport(null)}>
          <div className="bg-surface-200 border border-surface-300 rounded-lg p-6 max-w-2xl max-h-[80vh] overflow-y-auto m-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-4">
              <h3 className="font-medium">Agent 报告</h3>
              <button onClick={() => setShowReport(null)} className="text-tertiary hover:text-primary">✕</button>
            </div>
            <pre className="text-sm text-primary whitespace-pre-wrap font-mono">{showReport}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
