interface Props {
  message?: string;
}

export default function GeneratingView({
  message = "Generando el caso…",
}: Readonly<Props>) {
  return (
    <section className="panel generating" role="status">
      <span className="spinner" aria-hidden="true" />
      <p>{message}</p>
    </section>
  );
}
