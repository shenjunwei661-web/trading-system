import { useState } from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import StatusBar from './StatusBar';
import { Menu, X } from 'lucide-react';

export default function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden">
      {/* 桌面端侧边栏 */}
      <div className="hidden md:flex">
        <Sidebar />
      </div>

      {/* 手机端侧边栏 - 遮罩 */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-40 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* 手机端侧边栏 - 抽屉 */}
      <div
        className={`fixed left-0 top-0 h-full z-50 transform transition-transform duration-200 ease-in-out md:hidden ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <Sidebar onClose={() => setSidebarOpen(false)} />
      </div>

      <main className="flex-1 flex flex-col overflow-hidden">
        {/* 手机端顶部导航栏 */}
        <div className="md:hidden flex items-center justify-between px-4 py-3 border-b border-surface-300/50 bg-surface-100/80 backdrop-blur-xl sticky top-0 z-30">
          <button
            onClick={() => setSidebarOpen(true)}
            className="p-2 -ml-2 rounded-lg hover:bg-surface-300/50 text-secondary"
          >
            <Menu size={22} />
          </button>
          <h1 className="text-sm font-semibold text-primary">顶级币圈交易系统</h1>
          <div className="w-9" />
        </div>

        {/* 内容区 */}
        <div className="flex-1 overflow-y-auto">
          <div className="p-3 md:p-6">
            <Outlet />
          </div>
        </div>

        <StatusBar />
      </main>
    </div>
  );
}
