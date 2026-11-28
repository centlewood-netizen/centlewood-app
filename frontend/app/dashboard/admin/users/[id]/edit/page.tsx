import AdminPanel from '../../../../AdminPanel';

export default async function AdminUserEditPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <AdminPanel panel="user-edit" userId={id} />;
}
