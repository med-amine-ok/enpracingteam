"use client";

import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageShell } from "@/components/ui/page-shell";
import { useRouter } from "@/i18n/navigation";
import { ApiError } from "@/lib/api/errors";
import { errorText } from "@/lib/error-text";
import { useScan } from "./queries";

/** What a scanned label opens: straight to the page of its item. */
export function ScanPage() {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const { scanId } = useParams<{ scanId: string }>();
  const router = useRouter();
  const scan = useScan(scanId);
  const found = scan.data?.id;

  useEffect(() => {
    if (found) {
      router.replace(`/workshop/${found}`);
    }
  }, [found, router]);

  return (
    <PageShell>
      <BackLink href="/workshop">{t("title")}</BackLink>
      {scan.isError ? (
        <Alert tone="error">
          {scan.error instanceof ApiError && scan.error.status === 404
            ? t("unknownLabel")
            : errorText(scan.error, tErrors)}
        </Alert>
      ) : (
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      )}
    </PageShell>
  );
}
