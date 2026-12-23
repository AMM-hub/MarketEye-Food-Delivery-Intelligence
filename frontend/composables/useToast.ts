export type ToastType = "success" | "error" | "info";

export interface ToastItem {
  id: number;
  message: string;
  type: ToastType;
}

export function useToast() {
  const toasts = useState<ToastItem[]>("me_toasts", () => []);
  const counter = useState<number>("me_toast_seq", () => 1);

  function dismiss(id: number) {
    toasts.value = toasts.value.filter((t) => t.id !== id);
  }

  function notify(message: string, type: ToastType = "info", durationMs = 4000) {
    const id = counter.value++;
    toasts.value = [...toasts.value, { id, message, type }];
    if (import.meta.client && durationMs > 0) {
      setTimeout(() => dismiss(id), durationMs);
    }
  }

  return { toasts, notify, dismiss };
}
