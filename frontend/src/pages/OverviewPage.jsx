import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, extractApiError } from '../api/client';
import { ErrorBanner } from '../components/StatusBadge';

export default function OverviewPage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getAnalyticsSummary()
      .then((data) => {
        if (active) {
          setSummary(data);
          setError('');
        }
      })
      .catch((err) => {
        if (active) setError(extractApiError(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <div className="card">Loading overview dashboard...</div>;
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Overview Dashboard</h1>
          <p className="page-subtitle">
            Real-time API summary of municipal bin fill levels, urgency, predictions, and routing.
          </p>
        </div>
      </div>

      <ErrorBanner message={error} />

      {summary && (
        <>
          <div className="kpi-grid">
            <div className="card">
              <div className="kpi-label">Total Registered Bins</div>
              <div className="kpi-value">{summary.total_bins}</div>
              <div className="kpi-foot">
                {summary.active_bins} active ({summary.using_simulated_data ? 'Simulated' : 'Live'})
              </div>
            </div>
            <div className="card">
              <div className="kpi-label">Urgent Attention Required</div>
              <div className="kpi-value" style={{ color: 'var(--danger)' }}>
                {summary.urgent_bins}
              </div>
              <div className="kpi-foot">Fill level &ge; 75%</div>
            </div>
            <div className="card">
              <div className="kpi-label">Average Fill Level</div>
              <div className="kpi-value">{summary.average_fill_level}%</div>
              <div className="kpi-foot">Across all registered bins</div>
            </div>
            <div className="card">
              <div className="kpi-label">Predictions Generated</div>
              <div className="kpi-value">{summary.total_predictions}</div>
              <div className="kpi-foot">
                Model: {summary.model_metadata?.model_version || 'Not loaded'}
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h2 className="card-title">Fill-Level Distribution</h2>
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer>
                  <BarChart data={summary.fill_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="range_label" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="count" name="Bins" fill="#15803d" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <h2 className="card-title">Latest Collection Route Summary</h2>
              {summary.latest_route ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: '0.92rem' }}>
                  <div>
                    <strong>Depot:</strong> {summary.latest_route.depot_name}
                  </div>
                  <div>
                    <strong>Stops Planned:</strong> {summary.latest_route.stops.length}
                  </div>
                  <div>
                    <strong>Estimated Distance:</strong> {summary.latest_route.estimated_distance_km} km{' '}
                    <span className="badge badge-info">{summary.latest_route.routing_mode}</span>
                  </div>
                  <div>
                    <strong>Estimated Duration:</strong> {summary.latest_route.estimated_duration_minutes} min
                  </div>
                  <div>
                    <strong>Baseline Comparison:</strong>{' '}
                    {summary.latest_route.distance_saved_km >= 0
                      ? `Saved ${summary.latest_route.distance_saved_km} km (${summary.latest_route.distance_saved_pct}%) vs input-order`
                      : `Input-order was ${Math.abs(summary.latest_route.distance_saved_km)} km shorter`}
                  </div>
                </div>
              ) : (
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
                  No collection routes have been generated yet. Visit the Route Optimizer to plan a route.
                </p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
