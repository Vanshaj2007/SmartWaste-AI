import { useCallback, useEffect, useState } from 'react';
import { Plus, RefreshCw, Trash2 } from 'lucide-react';
import { api, extractApiError } from '../api/client';
import { ErrorBanner, FillBadge } from '../components/StatusBadge';

const EMPTY_FORM = {
  bin_code: '',
  name: '',
  zone: 'Central',
  latitude: '28.6289',
  longitude: '77.2065',
  capacity_liters: '240',
  current_fill_level: '25',
};

export default function BinsPage() {
  const [bins, setBins] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [search, setSearch] = useState('');
  const [zoneFilter, setZoneFilter] = useState('');
  const [urgentOnly, setUrgentOnly] = useState(false);

  const [form, setForm] = useState(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [selectedBin, setSelectedBin] = useState(null);

  const loadBins = useCallback(() => {
    setLoading(true);
    const params = { limit: 100 };
    if (search.trim()) params.q = search.trim();
    if (zoneFilter) params.zone = zoneFilter;
    if (urgentOnly) params.urgent_only = true;

    api
      .getBins(params)
      .then((data) => {
        setBins(data.items);
        setTotal(data.total);
        setError('');
      })
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, [search, zoneFilter, urgentOnly]);

  useEffect(() => {
    loadBins();
  }, [loadBins]);

  async function handleCreate(e) {
    e.preventDefault();
    setError('');
    setSuccess('');

    const lat = Number(form.latitude);
    const lon = Number(form.longitude);
    const cap = Number(form.capacity_liters);
    const fill = Number(form.current_fill_level);

    if (!form.bin_code.trim() || !form.name.trim()) {
      setError('Bin code and name are required.');
      return;
    }
    if (Number.isNaN(lat) || lat < -90 || lat > 90) {
      setError('Latitude must be between -90 and 90.');
      return;
    }
    if (Number.isNaN(lon) || lon < -180 || lon > 180) {
      setError('Longitude must be between -180 and 180.');
      return;
    }
    if (Number.isNaN(fill) || fill < 0 || fill > 100) {
      setError('Fill level must be between 0 and 100.');
      return;
    }

    setSubmitting(true);
    try {
      await api.createBin({
        bin_code: form.bin_code.trim(),
        name: form.name.trim(),
        zone: form.zone.trim() || 'Central',
        latitude: lat,
        longitude: lon,
        capacity_liters: cap,
        current_fill_level: fill,
        is_simulated: true,
      });
      setForm(EMPTY_FORM);
      setSuccess('Waste bin created and persisted to database.');
      loadBins();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleQuickFillUpdate(bin, nextFill) {
    setError('');
    setSuccess('');
    try {
      await api.updateBin(bin.id, { current_fill_level: nextFill });
      setSuccess(`Updated ${bin.bin_code} fill level to ${nextFill}%.`);
      loadBins();
      if (selectedBin?.id === bin.id) {
        const detail = await api.getBin(bin.id);
        setSelectedBin(detail);
      }
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function handleDelete(bin) {
    setError('');
    setSuccess('');
    try {
      await api.deleteBin(bin.id);
      setSuccess(`Deleted bin ${bin.bin_code}.`);
      if (selectedBin?.id === bin.id) setSelectedBin(null);
      loadBins();
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  async function handleInspect(binId) {
    try {
      const detail = await api.getBin(binId);
      setSelectedBin(detail);
    } catch (err) {
      setError(extractApiError(err));
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Waste Bin Management</h1>
          <p className="page-subtitle">
            Register, search, filter, and update municipal waste bins ({total} matching).
          </p>
        </div>
        <button className="btn btn-secondary" onClick={loadBins} type="button">
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      <ErrorBanner message={error} />
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card" style={{ marginBottom: '1.25rem' }}>
        <h2 className="card-title">Add New Waste Bin</h2>
        <form onSubmit={handleCreate}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="bin_code">Bin Code</label>
              <input
                id="bin_code"
                placeholder="BIN-019"
                value={form.bin_code}
                onChange={(e) => setForm({ ...form, bin_code: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="bin_name">Location Name</label>
              <input
                id="bin_name"
                placeholder="City Park Gate"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="bin_zone">Zone</label>
              <select
                id="bin_zone"
                value={form.zone}
                onChange={(e) => setForm({ ...form, zone: e.target.value })}
              >
                <option value="Central">Central</option>
                <option value="North">North</option>
                <option value="South">South</option>
                <option value="East">East</option>
                <option value="West">West</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="bin_lat">Latitude</label>
              <input
                id="bin_lat"
                type="number"
                step="0.0001"
                value={form.latitude}
                onChange={(e) => setForm({ ...form, latitude: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="bin_lon">Longitude</label>
              <input
                id="bin_lon"
                type="number"
                step="0.0001"
                value={form.longitude}
                onChange={(e) => setForm({ ...form, longitude: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="bin_cap">Capacity (L)</label>
              <input
                id="bin_cap"
                type="number"
                value={form.capacity_liters}
                onChange={(e) => setForm({ ...form, capacity_liters: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="bin_fill">Current Fill (%)</label>
              <input
                id="bin_fill"
                type="number"
                step="0.5"
                value={form.current_fill_level}
                onChange={(e) => setForm({ ...form, current_fill_level: e.target.value })}
              />
            </div>
          </div>
          <div style={{ marginTop: '0.9rem' }}>
            <button className="btn" type="submit" disabled={submitting}>
              <Plus size={16} /> {submitting ? 'Saving...' : 'Create Bin'}
            </button>
          </div>
        </form>
      </div>

      <div className="card" style={{ marginBottom: '1.25rem' }}>
        <div className="form-grid" style={{ marginBottom: '1rem', alignItems: 'end' }}>
          <div className="field">
            <label htmlFor="search_bins">Search Code or Name</label>
            <input
              id="search_bins"
              placeholder="Search BIN-001 or Connaught..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="filter_zone">Filter by Zone</label>
            <select
              id="filter_zone"
              value={zoneFilter}
              onChange={(e) => setZoneFilter(e.target.value)}
            >
              <option value="">All Zones</option>
              <option value="Central">Central</option>
              <option value="North">North</option>
              <option value="South">South</option>
              <option value="East">East</option>
              <option value="West">West</option>
            </select>
          </div>
          <div className="field">
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={urgentOnly}
                onChange={(e) => setUrgentOnly(e.target.checked)}
              />
              Urgent Only (&ge; 75%)
            </label>
          </div>
        </div>

        {loading ? (
          <p>Loading bins...</p>
        ) : bins.length === 0 ? (
          <p style={{ color: 'var(--text-secondary)' }}>No waste bins match your filters.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Name</th>
                  <th>Zone</th>
                  <th>Capacity</th>
                  <th>Status</th>
                  <th>Est. Full In</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {bins.map((b) => (
                  <tr key={b.id}>
                    <td>
                      <button
                        type="button"
                        onClick={() => handleInspect(b.id)}
                        style={{
                          background: 'none',
                          border: 'none',
                          color: 'var(--accent)',
                          fontWeight: 600,
                          cursor: 'pointer',
                          padding: 0,
                        }}
                      >
                        {b.bin_code}
                      </button>
                    </td>
                    <td>{b.name}</td>
                    <td>{b.zone}</td>
                    <td>{b.capacity_liters} L</td>
                    <td>
                      <FillBadge fillLevel={b.current_fill_level} isUrgent={b.is_urgent} />
                    </td>
                    <td>
                      {b.latest_predicted_hours != null
                        ? `${b.latest_predicted_hours} h`
                        : '—'}
                    </td>
                    <td style={{ display: 'flex', gap: '0.4rem' }}>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ padding: '0.3rem 0.55rem', fontSize: '0.78rem' }}
                        onClick={() =>
                          handleQuickFillUpdate(b, Math.min(100, Math.round(b.current_fill_level + 10)))
                        }
                      >
                        +10%
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ padding: '0.3rem 0.55rem', fontSize: '0.78rem' }}
                        onClick={() => handleQuickFillUpdate(b, 0)}
                        title="Mark collected (reset fill to 0%)"
                      >
                        Empty
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger"
                        style={{ padding: '0.3rem 0.55rem', fontSize: '0.78rem' }}
                        onClick={() => handleDelete(b)}
                        aria-label={`Delete ${b.bin_code}`}
                      >
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedBin && (
        <div className="card">
          <h2 className="card-title">
            Bin Details: {selectedBin.bin_code} — {selectedBin.name}
          </h2>
          <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
            Coordinates: ({selectedBin.latitude}, {selectedBin.longitude}) | Capacity:{' '}
            {selectedBin.capacity_liters} L | Source:{' '}
            {selectedBin.is_simulated ? 'Simulated' : 'Manual/Sensor'}
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Reading Timestamp</th>
                  <th>Observed Fill (%)</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {selectedBin.recent_readings.map((r) => (
                  <tr key={r.id}>
                    <td>{new Date(r.reading_timestamp).toLocaleString()}</td>
                    <td>{r.observed_fill_level}%</td>
                    <td>{r.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
