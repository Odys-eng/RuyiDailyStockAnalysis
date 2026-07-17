import type React from 'react';
import { cn } from '../../utils/cn';

interface AppPageProps {
  children: React.ReactNode;
  className?: string;
}

export const AppPage: React.FC<AppPageProps> = ({ children, className = '' }) => {
  return (
    <main data-testid="app-page" className={cn('app-page mx-auto h-full min-h-0 w-full', className)}>
      {children}
    </main>
  );
};
