export type OperatingMode = "MODE_A" | "MODE_B" | "MODE_C";
export type UILang = "en" | "ar";

export interface AuthSessionUser {
  email: string;
  role: string;
  tenant_id: string;
}

export function useWorkspace() {
  const operatingMode = useState<OperatingMode>("me_mode", () => "MODE_C");
  const lang = useState<UILang>("me_lang", () => "en");
  const mobileExecView = useState<boolean>("me_mobile_exec", () => false);
  const sidebarOpen = useState<boolean>("me_sidebar_open", () => false);
  const authModalOpen = useState<boolean>("me_auth_modal_open", () => false);
  const activeEvidenceId = useState<string | null>("me_evidence_id", () => null);
  const authToken = useState<string | null>("me_auth_token", () => null);
  const authUser = useState<AuthSessionUser | null>("me_auth_user", () => null);

  function openEvidence(evidenceId: string | null | undefined) {
    if (evidenceId) {
      activeEvidenceId.value = evidenceId;
    }
  }

  function closeEvidence() {
    activeEvidenceId.value = null;
  }

  function setAuth(token: string, user: AuthSessionUser) {
    authToken.value = token;
    authUser.value = user;
  }

  function clearAuth() {
    authToken.value = null;
    authUser.value = null;
  }

  function openAuthModal() {
    authModalOpen.value = true;
  }

  function closeAuthModal() {
    authModalOpen.value = false;
  }

  function toggleSidebar(force?: boolean) {
    sidebarOpen.value = typeof force === "boolean" ? force : !sidebarOpen.value;
  }

  return {
    operatingMode,
    lang,
    mobileExecView,
    sidebarOpen,
    authModalOpen,
    activeEvidenceId,
    authToken,
    authUser,
    openEvidence,
    closeEvidence,
    setAuth,
    clearAuth,
    openAuthModal,
    closeAuthModal,
    toggleSidebar,
  };
}
