import '@testing-library/jest-dom/vitest'

// jsdom ne fournit pas matchMedia ni scrollIntoView : versions neutres pour les tests.
if (!window.matchMedia)
  window.matchMedia = ((q: string) => ({ matches: false, media: q, onchange: null, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false })) as unknown as typeof window.matchMedia
Element.prototype.scrollIntoView = function () {}
window.scrollTo = (() => {}) as typeof window.scrollTo
if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:test'
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {}
