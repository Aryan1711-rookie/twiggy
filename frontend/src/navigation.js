import { useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { pathFor } from './routes.js';

export function useAppNavigate() {
  const navigate = useNavigate();
  return useCallback(page => navigate(pathFor(page)), [navigate]);
}
