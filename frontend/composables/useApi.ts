export function useApi() {
  const config = useRuntimeConfig();
  const { operatingMode, authToken } = useWorkspace();

  async function apiFetch<T>(path: string, options: any = {}): Promise<T> {
    const headers: Record<string, string> = {
      "X-Tenant-Mode": operatingMode.value,
      ...(authToken.value ? { Authorization: `Bearer ${authToken.value}` } : {}),
      ...(options.headers || {}),
    };
    return await $fetch<T>(`${config.public.apiBase}${path}`, {
      ...options,
      headers,
    });
  }

  return {
    apiBase: config.public.apiBase,
    apiFetch,
  };
}
