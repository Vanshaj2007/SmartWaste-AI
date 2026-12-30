export function FillBadge({ fillLevel, isUrgent }) {
  if (isUrgent || fillLevel >= 75) {
    return <span className="badge badge-danger">Urgent ({fillLevel.toFixed(1)}%)</span>;
  }
  if (fillLevel >= 50) {
    return <span className="badge badge-warning">Moderate ({fillLevel.toFixed(1)}%)</span>;
  }
  return <span className="badge badge-success">Normal ({fillLevel.toFixed(1)}%)</span>;
}

export function ErrorBanner({ message }) {
  if (!message) return null;
  return (
    <div className="alert alert-error" role="alert">
      <strong>Error:</strong> <span>{message}</span>
    </div>
  );
}
