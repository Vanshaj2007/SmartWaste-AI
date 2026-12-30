import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from 'react-leaflet';

export default function RouteMap({ bins = [], route = null }) {
  const center = route
    ? [route.depot_latitude, route.depot_longitude]
    : bins.length > 0
      ? [bins[0].latitude, bins[0].longitude]
      : [28.6289, 77.2065];

  const polylineCoords = route?.route_geometry?.coordinates || [];

  return (
    <div className="map-container">
      <MapContainer center={center} zoom={12} style={{ height: '100%', width: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {route && (
          <CircleMarker
            center={[route.depot_latitude, route.depot_longitude]}
            radius={10}
            pathOptions={{ color: '#0f172a', fillColor: '#0284c7', fillOpacity: 0.95 }}
          >
            <Popup>
              <strong>Depot: {route.depot_name}</strong>
              <br />
              Starting Location
            </Popup>
          </CircleMarker>
        )}

        {bins.map((b) => {
          const color = b.current_fill_level >= 75 ? '#b91c1c' : b.current_fill_level >= 50 ? '#b45309' : '#15803d';
          return (
            <CircleMarker
              key={b.id}
              center={[b.latitude, b.longitude]}
              radius={7}
              pathOptions={{ color, fillColor: color, fillOpacity: 0.85 }}
            >
              <Popup>
                <strong>{b.bin_code}</strong> — {b.name}
                <br />
                Fill: {b.current_fill_level}% | Zone: {b.zone}
              </Popup>
            </CircleMarker>
          );
        })}

        {polylineCoords.length > 1 && (
          <Polyline
            positions={polylineCoords}
            pathOptions={{ color: '#15803d', weight: 4, opacity: 0.85 }}
          />
        )}
      </MapContainer>
    </div>
  );
}
