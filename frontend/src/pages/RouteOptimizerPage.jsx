import { useEffect, useState } from 'react';
import { MapPin, Navigation } from 'lucide-react';
import { api, extractApiError } from '../api/client';
import RouteMap from '../components/RouteMap';
import { ErrorBanner } from '../components/StatusBadge';

const PRESET_DEPOTS = [
  { name: 'Central Municipal Depot', lat: 28.6289, lon: 77.2065 },
  { name: 'South Zone Transfer Hub', lat: 28.56, lon: 77.225 },
  { name: 'East Depot Facility', lat: 28.63, lon: 77.285 },
];

export default function RouteOptimizerPage() {
  const [bins, setBins] = useState([]);
  const [depotIdx, setDepotIdx] = useState(0);
  const [onlyUrgent, setOnlyUrgent] = useState(true);
  const [fillThreshold, setFillThreshold] = useState('75');
  const [maxStops, setMaxStops] = useState('10');
  const [vehicleCapacity, setVehicleCapacity] = useState('2500');
  const [speedKmh, setSpeedKmh] = useState('25');
  const [serviceMin, setServiceMin] = useState('4');

  const [route, setRoute] = useState(null);
  const [selectedStop, setSelectedStop] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getBins({ limit: 100 })
      .then((res) => setBins(res.items))
      .catch((err) => setError(extractApiError(err)));
  }, []);

  async function handleOptimize(e) {
    e.preventDefault();
    setError('');
    setSelectedStop(null);
    const depot = PRESET_DEPOTS[depotIdx];

    setLoading(true);
    try {
      const payload = {
        depot_name: depot.name,
        depot_latitude: depot.lat,
        depot_longitude: depot.lon,
        only_urgent: onlyUrgent,
        prioritize_urgent: true,
        urgency_fill_threshold: Number(fillThreshold) || 75,
        max_stops: maxStops ? Number(maxStops) : null,
        vehicle_capacity_liters: vehicleCapacity ? Number(vehicleCapacity) : null,
        travel_speed_kmh: Number(speedKmh) || 25,
        service_time_minutes: Number(serviceMin) || 4,
      };
      const res = await api.optimizeRoute(payload);
      setRoute(res);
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
          <h1 className="page-title">Route Optimization</h1>
          <p className="page-subtitle">
            Generate a Greedy Nearest-Neighbor collection route and compare against input-order baseline.
          </p>
        </div>
      </div>

      <ErrorBanner message={error} />

      <div className="card" style={{ marginBottom: '1.25rem' }}>
        <h2 className="card-title">Route Configuration</h2>
        <form onSubmit={handleOptimize}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="depot_select">Collection Depot</label>
              <select
                id="depot_select"
                value={depotIdx}
                onChange={(e) => setDepotIdx(Number(e.target.value))}
              >
                {PRESET_DEPOTS.map((d, idx) => (
                  <option key={d.name} value={idx}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="fill_thresh">Urgency Fill Threshold (%)</label>
              <input
                id="fill_thresh"
                type="number"
                value={fillThreshold}
                onChange={(e) => setFillThreshold(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="max_stops">Max Stops</label>
              <input
                id="max_stops"
                type="number"
                min="1"
                value={maxStops}
                onChange={(e) => setMaxStops(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="veh_cap">Vehicle Capacity (L)</label>
              <input
                id="veh_cap"
                type="number"
                value={vehicleCapacity}
                onChange={(e) => setVehicleCapacity(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="speed_kmh">Assumed Speed (km/h)</label>
              <input
                id="speed_kmh"
                type="number"
                value={speedKmh}
                onChange={(e) => setSpeedKmh(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="service_min">Service Time / Stop (min)</label>
              <input
                id="service_min"
                type="number"
                value={serviceMin}
                onChange={(e) => setServiceMin(e.target.value)}
              />
            </div>
          </div>

          <div style={{ marginTop: '0.85rem', display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.9rem' }}>
              <input
                type="checkbox"
                checked={onlyUrgent}
                onChange={(e) => setOnlyUrgent(e.target.checked)}
              />
              Collect only urgent bins
            </label>
            <button className="btn" type="submit" disabled={loading}>
              <Navigation size={16} />
              {loading ? 'Optimizing...' : 'Generate Suggested Route'}
            </button>
          </div>
        </form>
      </div>

      <div className="card" style={{ marginBottom: '1.25rem' }}>
        <h2 className="card-title">Interactive Bin & Route Map</h2>
        <RouteMap bins={bins} route={route} />
      </div>

      {route && (
        <div className="card">
          <h2 className="card-title">Suggested Route Summary</h2>
          <div className="kpi-grid">
            <div>
              <div className="kpi-label">Stops</div>
              <div className="kpi-value">{route.stops.length}</div>
            </div>
            <div>
              <div className="kpi-label">Total Distance</div>
              <div className="kpi-value">{route.estimated_distance_km} km</div>
              <div className="kpi-foot">{route.routing_mode}</div>
            </div>
            <div>
              <div className="kpi-label">Estimated Duration</div>
              <div className="kpi-value">{route.estimated_duration_minutes} min</div>
            </div>
            <div>
              <div className="kpi-label">vs Input-Order Baseline</div>
              <div className="kpi-value" style={{ color: 'var(--accent)' }}>
                {route.distance_saved_km >= 0
                  ? `-${route.distance_saved_km} km`
                  : `+${Math.abs(route.distance_saved_km)} km`}
              </div>
              <div className="kpi-foot">
                Baseline: {route.baseline_distance_km} km ({route.distance_saved_pct}% diff)
              </div>
            </div>
          </div>

          {route.summary_notes && (
            <div className="alert alert-info">{route.summary_notes}</div>
          )}

          {route.stops.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)' }}>
              No eligible bins matched your filter criteria.
            </p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Seq</th>
                    <th>Bin</th>
                    <th>Zone</th>
                    <th>Fill</th>
                    <th>Leg Distance</th>
                    <th>Cumulative</th>
                    <th>Est. Arrival</th>
                  </tr>
                </thead>
                <tbody>
                  {route.stops.map((s) => (
                    <tr
                      key={s.id}
                      onClick={() => setSelectedStop(s)}
                      style={{ cursor: 'pointer' }}
                    >
                      <td>
                        <span className="badge badge-success">#{s.stop_sequence}</span>
                      </td>
                      <td>
                        <MapPin size={13} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                        {s.bin_code} — {s.bin_name}
                      </td>
                      <td>{s.zone}</td>
                      <td>{s.current_fill_level}%</td>
                      <td>{s.distance_from_prev_km} km</td>
                      <td>{s.cumulative_distance_km} km</td>
                      <td>{s.estimated_arrival_minutes} min</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {selectedStop && (
            <div className="alert alert-success" style={{ marginTop: '0.85rem' }}>
              Selected Stop #{selectedStop.stop_sequence}: {selectedStop.bin_code} (
              {selectedStop.bin_name}) at ({selectedStop.latitude}, {selectedStop.longitude}) —
              Fill {selectedStop.current_fill_level}%
            </div>
          )}
        </div>
      )}
    </div>
  );
}
