import { useEffect, useState } from 'react';
import { api, extractApiError } from '../api/client';
import { ErrorBanner } from '../components/StatusBadge';

export default function SettingsPage() {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getHealth()
      .then((res) => {
        setHealth(res);
        setError('');
      })
      .catch((err) => setError(extractApiError(err)));
  }, []);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Settings & System Information</h1>
          <p className="page-subtitle">
            Backend connectivity, ML model status, data source disclosure, and local setup guide.
          </p>
        </div>
      </div>

      <ErrorBanner message={error} />

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title">System Status</h2>
          {health ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem', fontSize: '0.92rem' }}>
              <div>
                <strong>API Status:</strong>{' '}
                <span className="badge badge-success">{health.status}</span>
              </div>
              <div>
                <strong>Database:</strong>{' '}
                <span className="badge badge-success">{health.database}</span>
              </div>
              <div>
                <strong>ML Model Loaded:</strong>{' '}
                {health.model_loaded ? (
                  <span className="badge badge-success">Yes ({health.model_version})</span>
                ) : (
                  <span className="badge badge-danger">No</span>
                )}
              </div>
              <div>
                <strong>Data Mode:</strong>{' '}
                {health.using_simulated_data
                  ? 'Simulated / Synthetic Prototype Data'
                  : 'Production Sensor Data'}
              </div>
              <div>
                <strong>Checked At:</strong> {new Date(health.timestamp).toLocaleString()}
              </div>
            </div>
          ) : (
            <p style={{ color: 'var(--text-secondary)' }}>Checking API health...</p>
          )}
        </div>

        <div className="card">
          <h2 className="card-title">Local Development Quick Reference</h2>
          <pre
            style={{
              background: 'var(--bg-muted)',
              padding: '0.85rem',
              borderRadius: '8px',
              fontSize: '0.8rem',
              overflowX: 'auto',
            }}
          >
{`# 1. Start PostgreSQL & run migrations
alembic upgrade head
python -m app.db.seed

# 2. Train RandomForest model
python -m app.ml.train

# 3. Start FastAPI backend
uvicorn app.main:app --reload --port 8000

# 4. Start React frontend
npm run dev`}
          </pre>
        </div>
      </div>
    </div>
  );
}
