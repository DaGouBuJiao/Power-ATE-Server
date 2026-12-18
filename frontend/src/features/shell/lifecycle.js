import { onMounted, onScopeDispose } from 'vue'

// Every shell resource belongs to the root component's effect scope.
export function useShellResource(resource) {
  if (resource.start) onMounted(resource.start)
  onScopeDispose(resource.dispose)
  return resource
}
