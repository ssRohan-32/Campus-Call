import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, CheckCheck, ExternalLink } from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { Badge, EmptyState, LoadingSpinner, PageHeader, Pagination } from '../../components/ui';
import { formatRelative } from '../../utils/format';

export default function NotificationsPage() {
  const { setUnreadNotifications } = useAuth();
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/users/notifications', { unread_only: unreadOnly ? 'true' : '', page, page_size: 15 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
        setUnreadCount(d.unread_count || 0);
        setUnreadNotifications(d.unread_count || 0);
      })
      .finally(() => setLoading(false));
  }, [unreadOnly, page, setUnreadNotifications]);

  useEffect(() => {
    load();
  }, [load]);

  const markRead = async (id) => {
    await api.post(`/users/notifications/${id}/read`);
    load();
  };

  const markAll = async () => {
    await api.post('/users/notifications/read-all');
    toast.success('All notifications marked as read.');
    load();
  };

  const toneForType = (type) =>
    ({
      points: 'green',
      reward: 'sky',
      moderation: 'purple',
      report: 'rose',
      task: 'navy',
    }[type] || 'slate');

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Inbox"
        title="Notifications"
        subtitle={`${unreadCount} unread alert${unreadCount === 1 ? '' : 's'}`}
        actions={
          <>
            <button
              onClick={() => {
                setUnreadOnly((v) => !v);
                setPage(1);
              }}
              className="btn-secondary text-xs"
            >
              {unreadOnly ? 'Show All' : 'Unread Only'}
            </button>
            <button onClick={markAll} disabled={unreadCount === 0} className="btn-primary text-xs">
              <CheckCheck className="h-4 w-4" /> Mark All Read
            </button>
          </>
        }
      />

      {loading ? (
        <LoadingSpinner label="Loading notifications..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="All caught up!"
          description="You have no notifications matching this filter."
        />
      ) : (
        <div className="space-y-2.5">
          {items.map((n) => (
            <div
              key={n.id}
              className={`card flex flex-col justify-between gap-3 p-4 transition sm:flex-row sm:items-center ${
                n.is_read ? 'opacity-75' : 'border-l-4 border-l-skyaccent-500 bg-skyaccent-50/20'
              }`}
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={toneForType(n.type)}>{n.type}</Badge>
                  <span className="text-xs text-slate-400">{formatRelative(n.created_at)}</span>
                  {!n.is_read && <span className="h-2 w-2 rounded-full bg-skyaccent-500" />}
                </div>
                <p className="mt-1 text-sm font-bold text-navy-900">{n.title}</p>
                <p className="text-sm text-slate-600">{n.message}</p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {n.link_url && (
                  <Link
                    to={n.link_url}
                    onClick={() => !n.is_read && markRead(n.id)}
                    className="btn-secondary px-3 py-1.5 text-xs"
                  >
                    Open <ExternalLink className="h-3.5 w-3.5" />
                  </Link>
                )}
                {!n.is_read && (
                  <button
                    onClick={() => markRead(n.id)}
                    className="text-xs font-semibold text-skyaccent-700 hover:underline"
                  >
                    Mark read
                  </button>
                )}
              </div>
            </div>
          ))}
          <Pagination pagination={pagination} onPageChange={setPage} />
        </div>
      )}
    </div>
  );
}
