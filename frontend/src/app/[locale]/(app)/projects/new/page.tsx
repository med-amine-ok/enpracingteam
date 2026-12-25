import { getLocale } from "next-intl/server";
import { redirect } from "@/i18n/navigation";

/** Projects are created in one place; this address stays for links people kept. */
export default async function Page() {
  redirect({ href: "/projects/wizard", locale: await getLocale() });
}
