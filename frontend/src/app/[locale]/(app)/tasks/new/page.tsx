import { getLocale } from "next-intl/server";
import { redirect } from "@/i18n/navigation";

/** New work is a work order; this address stays for links people kept, until the Tasks pages are deleted. */
export default async function Page() {
  redirect({ href: "/work/orders/small-job", locale: await getLocale() });
}
