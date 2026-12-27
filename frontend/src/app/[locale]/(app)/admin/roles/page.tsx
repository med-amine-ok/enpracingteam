import { Suspense } from "react";
import { RolesAdmin } from "@/features/members/roles-admin";

export default function RolesAdminPage() {
  return (
    <Suspense>
      <RolesAdmin />
    </Suspense>
  );
}
