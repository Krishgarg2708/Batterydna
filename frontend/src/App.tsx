import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { token } from './api';
import Layout from './components/Layout';
import BatteryDetail from './pages/BatteryDetail';
import Dashboard from './pages/Dashboard';
import Login from './pages/Login';
import RegisterBattery from './pages/RegisterBattery';
import Registry from './pages/Registry';

function Protected({ children }: { children: React.ReactNode }) {
  return token() ? <>{children}</> : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<Protected><Layout /></Protected>}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/batteries" element={<Registry />} />
          <Route path="/batteries/:id" element={<BatteryDetail />} />
          <Route path="/register" element={<RegisterBattery />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
