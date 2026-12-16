export interface LocationSuggestion {
  id: string;
  title: string;
  address: string;
  city: string;
  state: string;
  country: string;
  latitude: number;
  longitude: number;
}

export interface SelectedLocation {
  id: string;
  name: string;
  address: string;
  city: string;
  state: string;
  country: string;
  latitude: number;
  longitude: number;
}

export interface LocationSearchResponse {
  success: boolean;
  results: LocationSuggestion[];
}
