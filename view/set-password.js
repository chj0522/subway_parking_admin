// 작업자 : 최현준
// 작업일 : 2026-12-29

const passwordForm = document.querySelector("#password-form");
const accountStatus = document.querySelector("#account-status");
const passwordResult = document.querySelector("#password-result");
const recoveryForm = document.querySelector("#recovery-form");
const callbackParams = new URLSearchParams(location.hash.slice(1) || location.search);
const callbackError = callbackParams.get("error_code") || callbackParams.get("error");
let accountClient;

async function initializePasswordPage() {
  try {
    accountClient = await Transit.db();
    if (callbackError) {
      accountStatus.textContent = "인증 링크가 만료되었거나 이미 사용되었습니다. 새 메일을 요청해 주세요.";
      history.replaceState(null, "", location.pathname);
      recoveryForm.hidden = false;
      return;
    }
    const { data, error } = await accountClient.auth.getSession();
    if (error) throw error;
    if (!data.session) {
      accountStatus.textContent = "유효한 초대 또는 재설정 세션이 없습니다. 새 인증 메일을 요청해 주세요.";
      recoveryForm.hidden = false;
      return;
    }
    const result = await accountClient.auth.getUser();
    if (result.error || !result.data.user) throw result.error || Error("인증된 계정이 없습니다.");
    accountStatus.textContent = result.data.user.email + " 계정의 비밀번호를 설정합니다.";
    passwordForm.hidden = false;
  } catch (error) {
    accountStatus.textContent = error.message;
    recoveryForm.hidden = false;
  }
}

passwordForm.addEventListener("submit", async event => {
  event.preventDefault();
  const password = document.querySelector("#password").value;
  const confirmation = document.querySelector("#password-confirm").value;
  if (password !== confirmation) {
    passwordResult.textContent = "비밀번호가 일치하지 않습니다.";
    return;
  }
  const button = passwordForm.querySelector("button");
  button.disabled = true;
  try {
    const { error } = await accountClient.auth.updateUser({ password });
    if (error) throw error;
    passwordForm.reset();
    passwordForm.hidden = true;
    passwordResult.textContent = "비밀번호가 설정되었습니다. 관리자 로그인 화면에서 이용할 수 있습니다.";
    await accountClient.auth.signOut({scope:"local"});
  } catch (error) {
    passwordResult.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
recoveryForm.addEventListener("submit", async event => {
  event.preventDefault();
  const button = recoveryForm.querySelector("button");
  button.disabled = true;
  try {
    const client = accountClient || await Transit.db();
    const {error} = await client.auth.resetPasswordForEmail(document.querySelector("#recovery-email").value.trim(), {
      redirectTo: location.origin + location.pathname
    });
    if (error) throw error;
    passwordResult.textContent = "메일을 요청했습니다. 해당 계정이 등록되어 있으면 재설정 링크가 발송됩니다.";
  } catch (error) {
    passwordResult.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
initializePasswordPage();
