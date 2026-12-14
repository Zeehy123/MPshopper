import { authed } from "./auth";

// the household endpoints (they need an internet connection)
export const getHousehold = () => authed("GET", "/household/");
export const createHousehold = (name) => authed("POST", "/household/", { name });
export const joinHousehold = (code) => authed("POST", "/household/join/", { code });
export const leaveHousehold = () => authed("POST", "/household/leave/", {});
export const dissolveHousehold = () => authed("DELETE", "/household/");
export const newInviteCode = () => authed("POST", "/household/code/", {});
export const removeMember = (userId) =>
  authed("POST", "/household/remove/", { user_id: userId });
