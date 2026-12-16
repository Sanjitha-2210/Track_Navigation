import { useCallback, useEffect, useRef, useState } from "react";
import axios from "axios";
import { searchLocations } from "../services/locationService";
import type { ApiClientError } from "../types/api";
import type { LocationSuggestion } from "../types/location";

const DEBOUNCE_MS = 350;
const MIN_QUERY_LENGTH = 2;

export interface UseLocationSearchResult {
  results: LocationSuggestion[];
  isLoading: boolean;
  error: ApiClientError | null;
  hasSearched: boolean;
  triggerSearch: (query: string) => void;
  clearSearch: () => void;
  retrySearch: (query: string) => void;
}

export function useLocationSearch(): UseLocationSearchResult {
  const [results, setResults] = useState<LocationSuggestion[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  const debounceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const requestIdRef = useRef(0);

  const cancelPending = useCallback(() => {
    if (debounceTimerRef.current !== null) {
      clearTimeout(debounceTimerRef.current);
      debounceTimerRef.current = null;
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
  }, []);

  const executeSearch = useCallback(
    async (rawQuery: string) => {
      const trimmed = rawQuery.trim();
      if (trimmed.length < MIN_QUERY_LENGTH) {
        setResults([]);
        setIsLoading(false);
        setError(null);
        setHasSearched(false);
        return;
      }

      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      const controller = new AbortController();
      abortControllerRef.current = controller;
      const currentRequestId = ++requestIdRef.current;

      setIsLoading(true);
      setError(null);

      try {
        const data = await searchLocations(trimmed, controller.signal);
        if (currentRequestId !== requestIdRef.current) {
          return;
        }
        setResults(data);
        setHasSearched(true);
      } catch (err) {
        if (axios.isCancel(err) || controller.signal.aborted) {
          return;
        }
        if (currentRequestId !== requestIdRef.current) {
          return;
        }
        setResults([]);
        setHasSearched(true);
        setError(err as ApiClientError);
      } finally {
        if (currentRequestId === requestIdRef.current) {
          setIsLoading(false);
        }
      }
    },
    []
  );

  const triggerSearch = useCallback(
    (query: string) => {
      cancelPending();
      // Clear stale suggestions immediately on input change
      setResults([]);
      setError(null);
      setHasSearched(false);

      const trimmed = query.trim();
      if (trimmed.length < MIN_QUERY_LENGTH) {
        setIsLoading(false);
        return;
      }

      setIsLoading(true);
      debounceTimerRef.current = setTimeout(() => {
        void executeSearch(trimmed);
      }, DEBOUNCE_MS);
    },
    [cancelPending, executeSearch]
  );

  const clearSearch = useCallback(() => {
    cancelPending();
    requestIdRef.current += 1;
    setResults([]);
    setIsLoading(false);
    setError(null);
    setHasSearched(false);
  }, [cancelPending]);

  const retrySearch = useCallback(
    (query: string) => {
      cancelPending();
      void executeSearch(query);
    },
    [cancelPending, executeSearch]
  );

  useEffect(() => {
    return () => {
      cancelPending();
    };
  }, [cancelPending]);

  return {
    results,
    isLoading,
    error,
    hasSearched,
    triggerSearch,
    clearSearch,
    retrySearch,
  };
}
