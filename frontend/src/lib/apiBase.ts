// API base URL utilities

import { getBackendUrl } from '../utils/getBackendUrl';

// Delegates to getBackendUrl so every caller resolves the backend the same way.
// This previously read VITE_BACKEND_URL directly and fell back to '', which
// pointed requests at the nginx origin on :3000. nginx serves the SPA there and
// has no /api proxy, so try_files returned index.html with a 200 - callers then
// saw an ok response and failed on JSON.parse of HTML.
export const getApiBase = (): string => {
  return getBackendUrl();
};

export const getApiUrl = (path: string): string => {
  const base = getApiBase();
  return `${base}${path}`;
};
