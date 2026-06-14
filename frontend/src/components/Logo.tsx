import React from 'react';

export const Logo: React.FC<{ className?: string }> = ({ className }) => (
  <svg viewBox="0 0 120 120" fill="none" xmlns="http://www.w3.org/2000/svg" className={className}>
    <path d="M60 15 L90 30 L60 45 L30 30 Z" fill="currentColor" opacity="0.3"/>
    <path d="M60 50 L90 65 L60 80 L30 65 Z" fill="currentColor" opacity="0.6"/>
    <path d="M60 85 L90 100 L60 115 L30 100 Z" fill="currentColor"/>
  </svg>
);
