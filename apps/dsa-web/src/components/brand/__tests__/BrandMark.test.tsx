import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { BrandMark } from '../BrandMark';

describe('BrandMark', () => {
  it('renders the fixed Chinese and English brand names', () => {
    render(<BrandMark />);

    expect(screen.getByText('如意金股')).toBeInTheDocument();
    expect(screen.getByText('RuyiDailyStockAnalysis')).toBeInTheDocument();
  });

  it('keeps the icon-only form free of unreadable text', () => {
    const { container } = render(<BrandMark compact />);

    expect(container.querySelector('img')).toHaveAttribute('src', '/brand/icon.svg');
    expect(screen.queryByText('如意金股')).not.toBeInTheDocument();
  });
});
