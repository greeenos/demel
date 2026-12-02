// Profile & goals: saved automatically when a field changes. Only the changed fields are sent, and the page
// is not re-rendered, so keyboard focus and the open section survive.
import { type Obj, fieldsNumeric } from './ui';
import { profileSummary } from './views';

type App = {
  state: () => Obj | null; setState: (s: Obj) => void; demo: () => boolean;
  api: (path: string, method?: string, body?: unknown) => Promise<any>; day: () => string;
};

const NUMBERS = ['height_cm', 'sleep_goal', 'steps_goal', 'calorie_goal', 'protein_goal', 'fiber_goal', 'carb_goal', 'fat_goal'];

export function createProfileSaver(app: App) {
  let timer = 0;
  const dirty = new Set<string>();

  async function save(form: HTMLFormElement) {
    clearTimeout(timer);
    const state = app.state()!;
    const note = form.querySelector<HTMLElement>('#profile-state')!;
    if (!form.checkValidity()) { note.textContent = 'Fix the highlighted value to save.'; note.dataset.state = 'error'; return; }
    const data = Object.fromEntries(new FormData(form).entries()) as Obj;
    fieldsNumeric(data, NUMBERS);
    data.birthdate = data.birthdate || null;
    data.offline_cache = !!form.querySelector<HTMLInputElement>('[name="offline_cache"]')?.checked;
    // Enter key (nothing marked changed) sends every field; a change event sends just that field.
    const names = dirty.size ? [...dirty] : Object.keys(data);
    const patch = Object.fromEntries(names.filter(k => k in data).map(k => [k, data[k]]));
    dirty.clear();
    note.textContent = 'Saving…'; note.dataset.state = 'saving';
    try {
      if (!app.demo()) await app.api('/profile', 'PUT', patch);
      const profile = { ...state.profile, ...patch };
      state.profile = profile;
      document.documentElement.dataset.theme = profile.theme || 'system';
      const name = String(profile.name || '').trim();
      const welcome = document.querySelector('.welcome');
      if (welcome?.firstChild) welcome.firstChild.textContent = name ? `Hi, ${name} ` : 'Welcome to your space ';
      const avatar = document.querySelector('.avatar');
      if (avatar) avatar.textContent = (name || 'V').charAt(0).toUpperCase();
      const summary = document.querySelector('#profile-summary');
      if (summary) summary.textContent = profileSummary(profile);
      if (profile.offline_cache && !app.demo()) localStorage.setItem('demel-snapshot', JSON.stringify(state)); else localStorage.removeItem('demel-snapshot');
      note.textContent = 'Saved'; note.dataset.state = 'saved';
      // Scores depend on age, sex and height: refresh the cached state in the background.
      if (!app.demo()) app.api('/state?day=' + app.day()).then(fresh => app.setState(fresh)).catch(() => {});
    } catch (err) {
      names.forEach(n => dirty.add(n));  // retry with the same fields next time
      note.textContent = (err as Error).message; note.dataset.state = 'error';
      throw err;
    }
  }

  /** A field changed: save shortly after (several quick changes become one request). */
  function queue(form: HTMLFormElement, field: string, failed: (e: Error) => void) {
    if (field) dirty.add(field);
    clearTimeout(timer);
    timer = window.setTimeout(() => save(form).catch(failed), 500);
  }

  return { save, queue };
}
