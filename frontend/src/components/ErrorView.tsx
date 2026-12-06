interface Props {
  message: string;
  onRetry?: () => void;
  onHome: () => void;
}

export default function ErrorView({ message, onRetry, onHome }: Readonly<Props>) {
  return (
    <section className="panel error-panel">
      <p role="alert" className="error-message">
        {message}
      </p>
      <div className="actions">
        {onRetry && (
          <button type="button" className="button primary" onClick={onRetry}>
            Reintentar
          </button>
        )}
        <button type="button" className="button" onClick={onHome}>
          Volver al inicio
        </button>
      </div>
    </section>
  );
}
