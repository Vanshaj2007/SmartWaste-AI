import axios from 'axios';

const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

export const apiClient = axios.create({
  baseURL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export function extractApiError(error) {
  if (error.response?.data?.detail) {
    if (typeof error.response.data.detail === 'string') {
      return error.response.data.detail;
    }
    return JSON.stringify(error.response.data.detail);
  }
  if (error.code === 'ECONNABORTED') {
    return 'Request timed out while contacting the backend API.';
  }
  if (error.message) {
    return error.message;
  }
  return 'An unexpected API error occurred.';
}

export const api = {
  getHealth: () => apiClient.get('/health').then((r) => r.data),
  getBins: (params = {}) => apiClient.get('/bins', { params }).then((r) => r.data),
  getBin: (id) => apiClient.get(`/bins/${id}`).then((r) => r.data),
  createBin: (payload) => apiClient.post('/bins', payload).then((r) => r.data),
  updateBin: (id, payload) => apiClient.patch(`/bins/${id}`, payload).then((r) => r.data),
  deleteBin: (id) => apiClient.delete(`/bins/${id}`),
  getPredictions: (params = {}) => apiClient.get('/predictions', { params }).then((r) => r.data),
  predictBin: (payload) => apiClient.post('/predictions/predict', payload).then((r) => r.data),
  optimizeRoute: (payload) => apiClient.post('/routes/optimize', payload).then((r) => r.data),
  getRoutes: (params = {}) => apiClient.get('/routes', { params }).then((r) => r.data),
  getRoute: (id) => apiClient.get(`/routes/${id}`).then((r) => r.data),
  getAnalyticsSummary: (params = {}) =>
    apiClient.get('/analytics/summary', { params }).then((r) => r.data),
};
