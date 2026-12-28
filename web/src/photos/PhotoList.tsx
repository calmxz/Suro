import { photoTypes } from './photo.ts';
import type { Warning } from './photo.ts';
import './photos.css';
import type { Photos } from './usePhotos.ts';

const warningTexts: Record<Warning, string> = {
  blurry: 'This photo looks blurry.',
  dark: 'This photo looks dark.',
  small: 'This photo is small, so its text can be hard to read.',
};

/** The chosen photos as pages. A warning is advice: the learner can use the photo anyway. */
export function PhotoList({
  photos,
  disabled,
  onChange,
}: {
  photos: Photos;
  disabled: boolean;
  onChange: () => void;
}) {
  const { list } = photos;
  const locked = disabled || photos.preparing;
  return (
    <section className="photos" aria-labelledby="photos-title">
      <h2 id="photos-title">Your photos</h2>
      <p>Each photo is one page. Put them in the order of the pages.</p>
      <ol>
        {list.map((photo, index) => {
          const page = `page ${index + 1}`;
          return (
            <li key={photo.id}>
              <img src={photo.url} alt={`Photo of ${page}`} />
              <div>
                <p className="photo-name">
                  Page {index + 1}: {photo.name}
                </p>
                {photo.warnings.map((warning) => (
                  <p key={warning} className="photo-warning">
                    {warningTexts[warning]}
                  </p>
                ))}
                {photo.warnings.length > 0 && (
                  <p>You can take it again and replace it, or use it anyway.</p>
                )}
                <div className="photo-actions">
                  <button
                    type="button"
                    disabled={locked || index === 0}
                    aria-label={`Move ${page} up`}
                    onClick={() => {
                      photos.move(photo.id, -1);
                      onChange();
                    }}
                  >
                    Move up
                  </button>
                  <button
                    type="button"
                    disabled={locked || index === list.length - 1}
                    aria-label={`Move ${page} down`}
                    onClick={() => {
                      photos.move(photo.id, 1);
                      onChange();
                    }}
                  >
                    Move down
                  </button>
                  <label className="photo-replace">
                    Replace {page}{' '}
                    <input
                      type="file"
                      accept={photoTypes.join(',')}
                      disabled={locked}
                      onChange={(event) => {
                        const [file] = event.target.files ?? [];
                        event.target.value = '';
                        if (file !== undefined) {
                          onChange();
                          void photos.replace(photo.id, file);
                        }
                      }}
                    />
                  </label>
                  <button
                    type="button"
                    disabled={locked}
                    aria-label={`Remove ${page}`}
                    onClick={() => {
                      photos.remove(photo.id);
                      onChange();
                    }}
                  >
                    Remove
                  </button>
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
