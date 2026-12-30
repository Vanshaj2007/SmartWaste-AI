import { BrowserRouter, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import AnalyticsPage from './pages/AnalyticsPage';
import BinsPage from './pages/BinsPage';
import OverviewPage from './pages/OverviewPage';
import PredictionsPage from './pages/PredictionsPage';
import RouteOptimizerPage from './pages/RouteOptimizerPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/bins" element={<BinsPage />} />
          <Route path="/predictions" element={<PredictionsPage />} />
          <Route path="/routes" element={<RouteOptimizerPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
