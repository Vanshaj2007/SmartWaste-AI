import { useEffect, useState } from 'react';
import { BrainCircuit } from 'lucide-react';
import { api, extractApiError } from '../api/client';
import { ErrorBanner } from '../components/StatusBadge';

export default function PredictionsPage() {
  const [bins, setBins] = useState([]);
  const [selectedBinId, setSelectedBinId] = useState('');
  const [customRate, setCustomRate] = useState('');
  const [hourOfDay, setHourOfDay] = useState('');
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [metadata, setMetadata] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function loadInitial() {
    try {
      const [binsRes, predRes, summaryRes] = await Promise.all([
        api.getBins({ limit: 100 }),
        api.getPredictions({ limit: 15 }),
        api.getAnalyticsSummary(),
      ]);
      setBins(binsRes.items);
      if (binsRes.items.length > 0 && !selectedBinId) {
        setSelectedBinId(String(binsRes.items[0].id));
      }
      setHistory(predRes.items);
      setMetadata(summaryRes.model_metadata);
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  useEffect(() => {
    loadInitial();
  }, []);

  async function handlePredict(e) {
    e.preventDefault();
    setError('');
    if (!selectedBinId) {
      setError('Please select a waste bin.');
      return;
    }

    const payload = { bin_id: Number(selectedBinId) };
    if (customRate !== '') {
      const rate = Number(customRate);
      if (Number.isNaN(rate) || rate < 0 || rate > 50) {
        setError('Generation rate must be between 0 and 50 %/hour.');
        return;
      }
      payload.recent_generation_rate_pct_per_hour = rate;
    }
    if (hourOfDay !== '') {
      const hod = Number(hourOfDay);
      if (Number.isNaN(hod) || hod < 0 || hod > 23) {
        setError('Hour of day must be between 0 and 23.');
        return;
      }
      payload.hour_of_day = hod;
    }

    setLoading(true);
    try {
      const pred = await api.predictBin(payload);
      setResult(pred);
      const predRes = await api.getPredictions({ limit: 15 });
      setHistory(predRes.items);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Prediction Centre</h1>
          <p className="page-subtitle">
            Estimate hours remaining before a bin reaches 100% capacity using RandomForestRegressor.
          </p>
        </div>
      </div>

      <ErrorBanner message={error} />

      <div className="alert alert-info">
        Predictions are statistical estimates based on a model trained on synthetic data — not a
        real-world operational guarantee.
      </div>

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title">Generate Fill-Time Prediction</h2>
          <form noValidate onSubmit={handlePredict}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="pred_bin">Select Waste Bin</label>
                <select
                  id="pred_bin"
                  value={selectedBinId}
                  onChange={(e) => setSelectedBinId(e.target.value)}
                >
                  {bins.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.bin_code} — {b.name} ({b.current_fill_level}%)
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="pred_rate">Generation Rate (%/hr, optional)</label>
                <input
                  id="pred_rate"
                  type="number"
                  step="0.1"
                  placeholder="Auto from readings"
                  value={customRate}
                  onChange={(e) => setCustomRate(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="pred_hour">Hour of Day (0-23, optional)</label>
                <input
                  id="pred_hour"
                  type="number"
                  min="0"
                  max="23"
                  placeholder="Current UTC hour"
                  value={hourOfDay}
                  onChange={(e) => setHourOfDay(e.target.value)}
                />
              </div>
            </div>
            <div style={{ marginTop: '1rem' }}>
              <button className="btn" type="submit" disabled={loading}>
                <BrainCircuit size={16} />
                {loading ? 'Predicting...' : 'Predict Time Until Full'}
              </button>
            </div>
          </form>

          {result && (
            <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border-color)' }}>
              <div className="kpi-label">Estimated Time Until Full</div>
              <div className="kpi-value" style={{ color: 'var(--accent)' }}>
                {result.predicted_time_until_full_hours} hours
              </div>
              <div className="kpi-foot">Model: {result.model_version}</div>
              {result.policy_note && (
                <div className="alert alert-info" style={{ marginTop: '0.75rem' }}>
                  {result.policy_note}
                </div>
              )}
              <h3 style={{ fontSize: '0.9rem', marginTop: '0.9rem' }}>Input Features Used</h3>
              <pre
                style={{
                  background: 'var(--bg-muted)',
                  padding: '0.75rem',
                  borderRadius: '8px',
                  fontSize: '0.8rem',
                  overflowX: 'auto',
                }}
              >
                {JSON.stringify(result.input_snapshot, null, 2)}
              </pre>
            </div>
          )}
        </div>

        <div className="card">
          <h2 className="card-title">Model Evaluation Metadata (Synthetic Test Set)</h2>
          {metadata ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: '0.9rem' }}>
              <div>
                <strong>Model Version:</strong> {metadata.model_version}
              </div>
              <div>
                <strong>Split Strategy:</strong> {metadata.split_strategy}
              </div>
              <div>
                <strong>Random Forest MAE:</strong> {metadata.metrics?.mae_hours} hours
              </div>
              <div>
                <strong>Random Forest RMSE:</strong> {metadata.metrics?.rmse_hours} hours
              </div>
              <div>
                <strong>Random Forest R²:</strong> {metadata.metrics?.r2_score}
              </div>
              <div>
                <strong>Median Baseline MAE:</strong> {metadata.baseline_metrics?.mae_hours} hours
              </div>
              <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: '0.5rem' }}>
                {metadata.disclaimer}
              </p>
            </div>
          ) : (
            <p style={{ color: 'var(--text-secondary)' }}>Model metadata unavailable.</p>
          )}
        </div>
      </div>

      <div className="card">
        <h2 className="card-title">Recent Predictions</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Bin</th>
                <th>Predicted Hours Remaining</th>
                <th>Fill at Prediction</th>
                <th>Model Version</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {history.map((p) => (
                <tr key={p.id}>
                  <td>{p.bin_code || `Bin #${p.bin_id}`}</td>
                  <td>{p.predicted_time_until_full_hours} h</td>
                  <td>{p.input_snapshot?.current_fill_level ?? '—'}%</td>
                  <td>{p.model_version}</td>
                  <td>{new Date(p.prediction_timestamp).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
