import './skeleton.css';

/** The shape of what comes, while the page waits for it. The page says in words what it waits for. */
export function Skeleton() {
  return (
    <div className="skeleton" aria-hidden="true">
      <div />
      <div />
      <div />
    </div>
  );
}
