import type React from 'react';
import { cn } from '../../utils/cn';

type BrandMarkProps = {
  compact?: boolean;
  className?: string;
  markClassName?: string;
  wordmarkClassName?: string;
};

export const BrandMark: React.FC<BrandMarkProps> = ({
  compact = false,
  className,
  markClassName,
  wordmarkClassName,
}) => (
  <div className={cn('flex min-w-0 items-center', compact ? 'justify-center' : 'gap-3', className)}>
    <img
      src="/brand/icon.svg"
      alt=""
      aria-hidden="true"
      className={cn('block shrink-0', markClassName)}
    />
    {!compact ? (
      <span className={cn('min-w-0 text-left', wordmarkClassName)}>
        <span className="block truncate font-semibold leading-tight text-foreground">如意金股</span>
        <span className="block truncate text-[0.625rem] font-medium leading-tight text-secondary-text">
          RuyiDailyStockAnalysis
        </span>
      </span>
    ) : null}
  </div>
);
