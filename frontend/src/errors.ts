// Error text by identifier (`10` P10). Wording other than the texts decisions fix is delegated (H7).
import { ApiError } from "./api/client";

const BY_IDENTIFIER: Record<string, string> = {
  InvalidCredentials: "That username and password don't match an account.", // one message for every cause (A5)
  CurrentPasswordIncorrect: "Your current password is incorrect.",
  PasswordTooShort: "That password is too short.",
  PasswordTooCommon: "That password is too common. Choose another.",
  OriginNotApproved: "This page's address isn't approved for this deployment.",
  MessageTooLong: "That message is too long.",
  UsernameAlreadyTaken: "That username is taken.",
  InvitationExpired: "That invitation has expired. Ask for a new one.",
  InvitationAlreadyUsed: "That invitation has already been used.",
  InvitationRevoked: "That invitation was revoked.",
  InvitationNotFound: "That invitation isn't valid.",
  AlreadyMember: "You're already a member of that server.",
  ChannelNameInvalid: "Use 1 to 80 characters: a–z, 0–9, dashes, and underscores.",
  ChannelNameTaken: "There's already a channel with that name.",
  ServerNameConfirmationMismatch: "That name doesn't match the server's name.",
  ServerNameInvalid: "That server name isn't allowed.",
  MemberRemovalForbidden: "You can't remove that member.",
  LastChannelDeletionForbidden: "A server needs at least one channel, so its last channel can't be deleted.",
  NotAMember: "That account isn't a member of this server.",
  RecoveryNotRequired: "That server has an administrator again, so it no longer needs recovery.",
  RecoveryTargetUnusable: "That account can't be made Administrator right now. Pick another way to recover the server.",
  ConversationReadOnly: "This conversation is read-only: the other account was deleted.",
  DirectMessageNoticeNotAcknowledged: "Please acknowledge the notice about direct messages first.",
  InvitationIssuanceLimitReached: "You've created a lot of invitations recently. Try again later.",
  UsernameInvalid: "Use 3 to 32 lowercase letters, digits, dots, dashes, or underscores.",
  UsernameReserved: "That username is reserved.",
  DisplayNameInvalid: "That display name isn't allowed.",
  PasswordTooLong: "That password is too long.",
  ServerRequiresAdministrator: "A server would be left without an administrator. Appoint another one first.",
  InstanceAdministratorDeletionForbidden: "An instance administrator's account can't be deleted.",
  EditWindowExpired: "The edit window for that message has closed.",
};

/** The refusal shown when the host already knows the answer is no, without asking (P20, UI-1). */
export const FORBIDDEN = "You can't do that.";

const BY_CATEGORY: Record<string, string> = {
  unauthenticated: "Please sign in.",
  forbidden: FORBIDDEN,
  not_found: "That isn't available.",
  conflict: "That conflicts with the current state. Refresh and try again.",
  validation_failed: "Check the highlighted fields.",
  unavailable: "Concord is temporarily unavailable.",
  outcome_unknown: "The request may not have completed. Check, then try again if needed.",
};

const BY_RULE: Record<string, string> = {
  missing: "Required.",
  string_too_short: "Too short.",
  string_too_long: "Too long.",
};

/**
 * Field-level refusals, keyed by the request's field name, to show beside each field (P10). A `validation_failed`
 * envelope names fields and rules, never the input (`05` P7); a domain identifier that concerns one field is
 * attributed to it through `owners` (for example `CurrentPasswordIncorrect` to the current-password field).
 */
export function fieldErrors(error: unknown, owners: Record<string, string> = {}): Record<string, string> {
  if (!(error instanceof ApiError)) return {};
  const result: Record<string, string> = {};
  if (error.domainError && owners[error.domainError]) {
    result[owners[error.domainError]] = describe(error);
  }
  const fields = (error.details as { fields?: { field: string; rule: string }[] } | null)?.fields ?? [];
  for (const { field, rule } of fields) {
    result[field] ??= BY_IDENTIFIER[rule] ?? BY_RULE[rule] ?? "Check this field.";
  }
  return result;
}

/** The form-level text for a refusal that no field owns, or `null` when every part is shown beside a field. */
export function formError(error: unknown, fields: Record<string, string>): string | null {
  if (error instanceof ApiError && error.category === "unavailable") return null; // the banner says it (P10)
  return Object.keys(fields).length ? null : describe(error);
}

/** The text for a refusal: by identifier, then by category, then the envelope's own message (P10). */
export function describe(error: unknown): string {
  if (!(error instanceof ApiError)) return "Something went wrong.";
  if (error.category === "rate_limited") {
    const when = error.retryAfter ? `Try again in ${error.retryAfter} seconds.` : "Try again later.";
    const named = error.domainError ? BY_IDENTIFIER[error.domainError] : undefined;
    return named ? `${named.replace(/ Try again later\.$/, "")} ${when}` : `Too many attempts. ${when}`;
  }
  if (error.category === "internal") {
    return `Something went wrong on the server${error.requestId ? ` (reference ${error.requestId})` : ""}.`;
  }
  return (error.domainError && BY_IDENTIFIER[error.domainError]) || BY_CATEGORY[error.category] || error.message;
}
