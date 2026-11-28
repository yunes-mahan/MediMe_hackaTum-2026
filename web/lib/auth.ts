/**
 * Sign-in with Microsoft Entra External ID (MSAL). The app never sees passwords:
 * Microsoft's pages handle sign-in, "Forgot password" and the email codes.
 * None of these values are secrets (see docs/auth-setup.md).
 */
import {
  InteractionRequiredAuthError,
  PublicClientApplication,
  type Configuration,
} from "@azure/msal-browser";

const tenantId = process.env.NEXT_PUBLIC_AUTH_TENANT_ID;
const subdomain = process.env.NEXT_PUBLIC_AUTH_TENANT_SUBDOMAIN;
const webClientId = process.env.NEXT_PUBLIC_AUTH_WEB_CLIENT_ID;
const apiClientId = process.env.NEXT_PUBLIC_AUTH_API_CLIENT_ID;

if (!tenantId || !subdomain || !webClientId || !apiClientId) {
  throw new Error(
    "Sign-in is not configured: set NEXT_PUBLIC_AUTH_TENANT_ID, NEXT_PUBLIC_AUTH_TENANT_SUBDOMAIN, " +
      "NEXT_PUBLIC_AUTH_WEB_CLIENT_ID and NEXT_PUBLIC_AUTH_API_CLIENT_ID in .env.local",
  );
}

/** The permission the API requires on every token. */
export const apiScopes = [`api://${apiClientId}/access_as_user`];

const config: Configuration = {
  auth: {
    clientId: webClientId,
    // With the tenant id: the tenant serves its sign-in metadata only there
    // (`https://<sub>.ciamlogin.com/` alone answers 400).
    authority: `https://${subdomain}.ciamlogin.com/${tenantId}`,
    knownAuthorities: [`${subdomain}.ciamlogin.com`],
    redirectUri: "/",
    postLogoutRedirectUri: "/",
  },
  cache: {
    // Survives new tabs and reloads, so people are not asked to sign in for each tab.
    // Tokens in browser storage are only as safe as the page against script
    // injection; React escapes all rendered text and the app renders no raw HTML.
    cacheLocation: "localStorage",
  },
};

let instance: PublicClientApplication | null = null;

/** One MSAL instance per browser tab (never on the server). */
export function getMsal(): PublicClientApplication {
  instance ??= new PublicClientApplication(config);
  return instance;
}

/**
 * Access token for the API, from the cache or refreshed silently. If the
 * sign-in has ended (e.g. long inactivity), starts a new sign-in and never returns.
 */
export async function getApiToken(): Promise<string> {
  const msal = getMsal();
  const account = msal.getActiveAccount() ?? msal.getAllAccounts()[0];
  if (!account) {
    await msal.loginRedirect({ scopes: apiScopes });
    return new Promise(() => {});
  }
  try {
    return (
      await msal.acquireTokenSilent({
        scopes: apiScopes,
        account,
        // Background renewal loads this empty page in a hidden frame; loading the
        // app there would start its own sign-in and never finish ("timed_out").
        redirectUri: `${window.location.origin}/redirect.html`,
      })
    ).accessToken;
  } catch (error) {
    if (error instanceof InteractionRequiredAuthError || (error as { errorCode?: string })?.errorCode === "timed_out") {
      await msal.acquireTokenRedirect({ scopes: apiScopes, account });
      return new Promise(() => {});
    }
    throw error;
  }
}
