import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

/** Unmounts anything rendered by a test so screens never leak between cases. */
afterEach(() => cleanup());
