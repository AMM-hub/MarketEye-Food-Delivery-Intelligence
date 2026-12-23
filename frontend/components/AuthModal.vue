<template>
  <div
    v-if="authModalOpen"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
    @click.self="closeAuthModal()"
  >
    <div
      role="dialog"
      aria-modal="true"
      class="surface-card w-full max-w-md p-5 space-y-4 shadow-2xl border-graphite-700"
    >
      <div class="flex items-start justify-between gap-3 border-b border-graphite-800 pb-3">
        <div>
          <h2 class="text-sm font-semibold text-slateink-100 flex items-center gap-2">
            <ShieldCheck class="h-4 w-4 text-emerald-400" />
            <span>{{ t.signInModalTitle }}</span>
          </h2>
          <p class="mt-1 text-xs text-slateink-400">{{ t.signInModalSub }}</p>
        </div>
        <button
          type="button"
          class="rounded p-1 text-slateink-400 hover:bg-graphite-800 hover:text-slateink-100"
          :aria-label="t.close"
          @click="closeAuthModal()"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <form class="space-y-3" @submit.prevent="signIn">
        <div>
          <label class="block text-xs text-slateink-300 mb-1">{{ t.emailLabel }}</label>
          <input
            v-model="loginEmail"
            type="email"
            required
            placeholder="analyst@marketeye.bh"
            class="input-control"
          />
        </div>
        <div>
          <label class="block text-xs text-slateink-300 mb-1">{{ t.passwordLabel }}</label>
          <input
            v-model="loginPassword"
            type="password"
            required
            placeholder="••••••••"
            class="input-control"
          />
        </div>

        <p v-if="loginError" class="rounded border border-rose-800/80 bg-rose-950/40 px-3 py-2 text-xs text-rose-300">
          {{ loginError }}
        </p>

        <div class="flex flex-wrap gap-1.5 pt-1 text-[10px] font-mono text-slateink-400">
          <span>Demo accounts:</span>
          <button type="button" class="underline hover:text-sky-300" @click="loginEmail = 'analyst@marketeye.bh'">
            analyst@marketeye.bh
          </button>
          <span>·</span>
          <button type="button" class="underline hover:text-sky-300" @click="loginEmail = 'custodian@marketeye.bh'">
            custodian@marketeye.bh
          </button>
        </div>

        <div class="flex items-center justify-end gap-2 pt-2 border-t border-graphite-800">
          <button type="button" class="btn-secondary" @click="closeAuthModal()">
            {{ t.close }}
          </button>
          <button type="submit" :disabled="submitting" class="btn-sky">
            {{ submitting ? "..." : t.signInBtn }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ShieldCheck, X } from "lucide-vue-next";

const { authModalOpen, closeAuthModal, setAuth, lang } = useWorkspace();
const { t } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const loginEmail = ref("analyst@marketeye.bh");
const loginPassword = ref("");
const loginError = ref("");
const submitting = ref(false);

function handleKeydown(ev: KeyboardEvent) {
  if (ev.key === "Escape" && authModalOpen.value) {
    closeAuthModal();
  }
}

onMounted(() => window.addEventListener("keydown", handleKeydown));
onBeforeUnmount(() => window.removeEventListener("keydown", handleKeydown));

async function signIn() {
  loginError.value = "";
  submitting.value = true;
  try {
    const res = await apiFetch<any>("/auth/login", {
      method: "POST",
      body: { email: loginEmail.value, password: loginPassword.value },
    });
    setAuth(res.access_token, {
      email: loginEmail.value,
      role: res.role,
      tenant_id: res.tenant_id,
    });
    loginPassword.value = "";
    closeAuthModal();
    notify(
      lang.value === "ar" ? `تم تسجيل الدخول بصلاحية ${res.role}` : `Signed in as ${res.role}`,
      "success"
    );
  } catch (err: any) {
    loginError.value = err?.data?.detail || (lang.value === "ar" ? "بيانات الاعتماد غير صالحة" : "Invalid credentials");
  } finally {
    submitting.value = false;
  }
}
</script>
