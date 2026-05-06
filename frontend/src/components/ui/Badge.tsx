import React from 'react';
import { getStatusColor, getStatusLabel } from '../../utils/helpers';

interface BadgeProps {
  status: string;
  label?: string;
  size?: 'sm' | 'md';
}

export const Badge: React.FC<BadgeProps> = ({ status, label, size = 'sm' }) => {
  const colorClass = getStatusColor(status);
  const displayLabel = label || getStatusLabel(status);
  const sizeClass = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-3 py-1 text-sm';

  return (
    <span className={`inline-flex items-center ${sizeClass} font-medium rounded-full border ${colorClass}`}>
      {displayLabel}
    </span>
  );
};
