import { apiDownload } from "../api/client";
import { useAuthStore } from "../stores/auth";
import { useToastStore } from "../stores/toast";
import { t } from "../i18n";
import { saveBlob } from "../utils/download";

// Shared by the course page panel and the account list.
export async function downloadCertificate(code) {
  const auth = useAuthStore();
  const { blob, filename } = await apiDownload(`/me/certificates/${code}/pdf`, { token: auth.token });
  saveBlob(blob, filename);
}

export async function copyVerificationLink(url) {
  const toasts = useToastStore();
  try {
    await navigator.clipboard.writeText(url);
    toasts.success(t("cert.linkCopied"));
  } catch {
    toasts.info(t("cert.linkCopyFailed"));
  }
}
