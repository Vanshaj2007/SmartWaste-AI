import { useEffect, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, extractApiError } from '../api/client';
import { ErrorBanner } from '../components/StatusBadge';

export default function AnalyticsPage() {
  const [summary, setSummary] = useState(null);
  const [routes, setRoutes] = useState([]);
  const [days, setDays] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    const params = days ? { days: Number(days) } : {};
    Promise.all([api.getAnalyticsSummary(params), api.getRoutes({ limit: 10 })])
      .then(([sumRes, routesRes]) => {
        setSummary(sumRes);
        setRoutes(routesRes.items);
        setError('');
      })
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, [days]);

  const readingsChartData =
    summary?.recent_readings
      ?.slice()
      .reverse()
      .map((r) => ({
        time: new Date(r.reading_timestamp).toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
        }),
        fill: r.observed_fill_level,
      })) || [];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Analytics & Model Performance</h1>
          <p className="page-subtitle">
            Historical readings, synthetic test-set model metrics, and collection route comparisons.
          </p>
        </div>
        <div className="field" style={{ minWidth: 160 }}>
          <label htmlFor="period_filter">Time Period</label>
          <select
            id="period_filter"
            value={days}
            onChange={(e) => setDays(e.target.value)}
          >
            <option value="">All Time</option>
            <option value="1">Last 24 Hours</option>
            <option value="7">Last 7 Days</option>
            <option value="30">Last 30 Days</option>
          </select>
        </div>
      </div>

      <ErrorBanner message={error} />

      {loading ? (
        <div className="card">Loading analytics...</div>
      ) : (
        <>
          <div className="alert alert-info">
            Predicted-vs-actual ground-truth charts are intentionally omitted until genuine
            post-prediction sensor observations are collected in production.
          </div>

          <div className="grid-2">
            <div className="card">
              <h2 className="card-title">Recent Observed Fill Readings (%)</h2>
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer>
                  <LineChart data={readingsChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="time" />
                    <YAxis domain={[0, 100]} />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="fill"
                      name="Fill (%)"
                      stroke="#15803d"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <h2 className="card-title">Model Evaluation (Held-Out Synthetic Test Set)</h2>
              {summary?.model_metadata ? (
                <table>
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th>Random Forest</th>
                      <th>Median Baseline</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>MAE (hours)</td>
                      <td>{summary.model_metadata.metrics?.mae_hours}</td>
                      <td>{summary.model_metadata.baseline_metrics?.mae_hours}</td>
                    </tr>
                    <tr>
                      <td>RMSE (hours)</td>
                      <td>{summary.model_metadata.metrics?.rmse_hours}</td>
                      <td>{summary.model_metadata.baseline_metrics?.rmse_hours}</td>
                    </tr>
                    <tr>
                      <td>R² Score</td>
                      <td>{summary.model_metadata.metrics?.r2_score}</td>
                      <td>{summary.model_metadata.baseline_metrics?.r2_score}</td>
                    </tr>
                  </tbody>
                </table>
              ) : (
                <p>No model evaluation metadata found.</p>
              )}
            </div>
          </div>

          <div className="card">
            <h2 className="card-title">Collection Run History & Baseline Comparison</h2>
            {routes.length === 0 ? (
              <p style={{ color: 'var(--text-secondary)' }}>No collection runs recorded yet.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Run ID</th>
                      <th>Depot</th>
                      <th>Stops</th>
                      <th>Optimized Dist.</th>
                      <th>Baseline Dist.</th>
                      <th>Saved</th>
                      <th>Est. Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {routes.map((r) => (
                      <tr key={r.id}>
                        <td>#{r.id}</td>
                        <td>{r.depot_name}</td>
                        <td>{r.stops.length}</td>
                        <td>{r.estimated_distance_km} km</td>
                        <td>{r.baseline_distance_km} km</td>
                        <td>
                          {r.distance_saved_km} km ({r.distance_saved_pct}%)
                        </td>
                        <td>{r.estimated_duration_minutes} min</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
