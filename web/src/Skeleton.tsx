import './skeleton.css';

/** The shape of what comes, while the page waits for it. It has no words, also not for a reader. */
export function Skeleton() {
  return (
    <div className="skeleton" aria-hidden="true">
      <div />
      <div />
      <div />
    </div>
  );
}
