export function authorizedMember(
  member: string | undefined | null,
  workspace: string,
  account: string,
) {
  const token = process.env.TWENTY_APP_ACCESS_TOKEN;
  if (!token || member !== account) return false;
  try {
    const claims = JSON.parse(
      Buffer.from(token.split(".")[1], "base64url").toString(),
    );
    return (
      claims.workspaceId === workspace && claims.userWorkspaceId === account
    );
  } catch {
    return false;
  }
}
