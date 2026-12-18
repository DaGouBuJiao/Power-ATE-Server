import { http } from '../api/http.js'

// Compatibility entry point; JSON transport policy lives in api/http.
export function useAPI() { return http }
