import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AppPage } from '../AppPage';

describe('AppPage', () => {
  it('uses the shared theme spacing and full-width scroll contract', () => {
    render(<AppPage className="space-y-5">content</AppPage>);

    const page = screen.getByTestId('app-page');
    expect(page).toHaveClass('app-page', 'h-full', 'min-h-0', 'w-full', 'space-y-5');
    expect(page).not.toHaveClass('max-w-7xl', 'px-4', 'md:px-6', 'lg:px-8');
  });
});
