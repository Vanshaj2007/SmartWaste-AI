import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { api } from './api/client';
import BinsPage from './pages/BinsPage';
import OverviewPage from './pages/OverviewPage';
import PredictionsPage from './pages/PredictionsPage';
import RouteOptimizerPage from './pages/RouteOptimizerPage';

vi.mock('./components/RouteMap', () => ({
  default: () => <div data-testid="mock-route-map">Map Mock</div>,
}));

vi.mock('recharts', async () => {
  const actual = await vi.importActual('recharts');
  return {
    ...actual,
    ResponsiveContainer: ({ children }) => <div style={{ width: 500, height: 300 }}>{children}</div>,
  };
});

describe('SmartWaste AI Frontend', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders overview loading state and API error state', async () => {
    vi.spyOn(api, 'getAnalyticsSummary').mockRejectedValueOnce(new Error('Network down'));
    render(
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Loading overview dashboard/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Network down/i);
    });
  });

  it('renders bin list from API', async () => {
    vi.spyOn(api, 'getBins').mockResolvedValueOnce({
      total: 1,
      skip: 0,
      limit: 100,
      items: [
        {
          id: 1,
          bin_code: 'BIN-001',
          name: 'Connaught Place North',
          zone: 'Central',
          latitude: 28.63,
          longitude: 77.22,
          capacity_liters: 240,
          current_fill_level: 88.5,
          is_urgent: true,
          latest_predicted_hours: 4.2,
          is_simulated: true,
        },
      ],
    });

    render(
      <MemoryRouter>
        <BinsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('BIN-001')).toBeInTheDocument();
      expect(screen.getByText('Connaught Place North')).toBeInTheDocument();
      expect(screen.getByText(/Urgent \(88.5%\)/i)).toBeInTheDocument();
    });
  });

  it('validates prediction form input before submitting', async () => {
    vi.spyOn(api, 'getBins').mockResolvedValueOnce({
      total: 1,
      items: [{ id: 1, bin_code: 'BIN-001', name: 'Test Bin', current_fill_level: 50 }],
    });
    vi.spyOn(api, 'getPredictions').mockResolvedValueOnce({ total: 0, items: [] });
    vi.spyOn(api, 'getAnalyticsSummary').mockResolvedValueOnce({ model_metadata: null });

    render(
      <MemoryRouter>
        <PredictionsPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByLabelText(/Generation Rate/i)).toBeInTheDocument());
    await userEvent.type(screen.getByLabelText(/Hour of Day/i), '99');
    await userEvent.click(screen.getByRole('button', { name: /Predict Time Until Full/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Hour of day must be between 0 and 23/i);
    });
  });

  it('renders route summary after optimization', async () => {
    vi.spyOn(api, 'getBins').mockResolvedValueOnce({ total: 0, items: [] });
    vi.spyOn(api, 'optimizeRoute').mockResolvedValueOnce({
      id: 1,
      depot_name: 'Central Municipal Depot',
      depot_latitude: 28.6289,
      depot_longitude: 77.2065,
      routing_mode: 'haversine_greedy',
      estimated_distance_km: 8.4,
      estimated_duration_minutes: 28.2,
      baseline_distance_km: 12.1,
      distance_saved_km: 3.7,
      distance_saved_pct: 30.58,
      summary_notes: 'Greedy Nearest-Neighbor heuristic.',
      stops: [
        {
          id: 10,
          stop_sequence: 1,
          bin_id: 1,
          bin_code: 'BIN-001',
          bin_name: 'Connaught Place North',
          zone: 'Central',
          latitude: 28.6328,
          longitude: 77.2197,
          current_fill_level: 88.5,
          distance_from_prev_km: 1.35,
          cumulative_distance_km: 1.35,
          estimated_arrival_minutes: 3.24,
        },
      ],
    });

    render(
      <MemoryRouter>
        <RouteOptimizerPage />
      </MemoryRouter>
    );

    await userEvent.click(screen.getByRole('button', { name: /Generate Suggested Route/i }));

    await waitFor(() => {
      expect(screen.getByText(/Suggested Route Summary/i)).toBeInTheDocument();
      expect(screen.getByText(/8.4 km/i)).toBeInTheDocument();
      expect(screen.getByText(/BIN-001 — Connaught Place North/i)).toBeInTheDocument();
    });
  });
});
