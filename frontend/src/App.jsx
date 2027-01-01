import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import ProtectedRoute from './components/ProtectedRoute';

import PublicLayout from './layouts/PublicLayout';
import StudentLayout from './layouts/StudentLayout';
import StaffLayout from './layouts/StaffLayout';

// Public Pages
import HomePage from './pages/public/HomePage';
import AboutPage from './pages/public/AboutPage';
import HowItWorksPage from './pages/public/HowItWorksPage';
import RewardsPreviewPage from './pages/public/RewardsPreviewPage';
import LoginPage from './pages/public/LoginPage';
import RegisterPage from './pages/public/RegisterPage';
import ContactPage from './pages/public/ContactPage';

// Student Pages
import StudentDashboard from './pages/student/StudentDashboard';
import BrowseTasksPage from './pages/student/BrowseTasksPage';
import TaskDetailPage from './pages/student/TaskDetailPage';
import CreateTaskPage from './pages/student/CreateTaskPage';
import MyPostedTasksPage from './pages/student/MyPostedTasksPage';
import MyAcceptedTasksPage from './pages/student/MyAcceptedTasksPage';
import TaskSubmissionPage from './pages/student/TaskSubmissionPage';
import RewardsMarketplacePage from './pages/student/RewardsMarketplacePage';
import MyRedeemedRewardsPage from './pages/student/MyRedeemedRewardsPage';
import PointsHistoryPage from './pages/student/PointsHistoryPage';
import NotificationsPage from './pages/student/NotificationsPage';
import ProfileSettingsPage from './pages/student/ProfileSettingsPage';

// Moderator Pages
import ModeratorDashboard from './pages/moderator/ModeratorDashboard';
import PendingApprovalsPage from './pages/moderator/PendingApprovalsPage';
import CompletionVerificationPage from './pages/moderator/CompletionVerificationPage';
import ReportedTasksPage from './pages/moderator/ReportedTasksPage';
import ModeratorTaskManagementPage from './pages/moderator/ModeratorTaskManagementPage';
import ModerationHistoryPage from './pages/moderator/ModerationHistoryPage';

// SuperAdmin Pages
import AdminDashboard from './pages/admin/AdminDashboard';
import StudentManagementPage from './pages/admin/StudentManagementPage';
import ModeratorManagementPage from './pages/admin/ModeratorManagementPage';
import AdminTaskManagementPage from './pages/admin/AdminTaskManagementPage';
import CategoryManagementPage from './pages/admin/CategoryManagementPage';
import PartnerManagementPage from './pages/admin/PartnerManagementPage';
import RewardManagementPage from './pages/admin/RewardManagementPage';
import PointsManagementPage from './pages/admin/PointsManagementPage';
import ActivityLogsPage from './pages/admin/ActivityLogsPage';
import PlatformSettingsPage from './pages/admin/PlatformSettingsPage';
import SecurityDashboardPage from './pages/admin/SecurityDashboardPage';
import SecuritySettingsPage from './pages/shared/SecuritySettingsPage';

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            {/* Public Routes */}
            <Route element={<PublicLayout />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/how-it-works" element={<HowItWorksPage />} />
              <Route path="/rewards" element={<RewardsPreviewPage />} />
              <Route path="/contact" element={<ContactPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
            </Route>

            {/* Student Routes */}
            <Route
              path="/student"
              element={
                <ProtectedRoute allowedRoles={['student']}>
                  <StudentLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<Navigate to="/student/dashboard" replace />} />
              <Route path="dashboard" element={<StudentDashboard />} />
              <Route path="tasks" element={<BrowseTasksPage />} />
              <Route path="tasks/create" element={<CreateTaskPage />} />
              <Route path="tasks/posted" element={<MyPostedTasksPage />} />
              <Route path="tasks/accepted" element={<MyAcceptedTasksPage />} />
              <Route path="tasks/:id" element={<TaskDetailPage />} />
              <Route path="tasks/:id/submit" element={<TaskSubmissionPage />} />
              <Route path="rewards" element={<RewardsMarketplacePage />} />
              <Route path="rewards/my" element={<MyRedeemedRewardsPage />} />
              <Route path="points" element={<PointsHistoryPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="security" element={<SecuritySettingsPage />} />
              <Route path="profile" element={<ProfileSettingsPage />} />
            </Route>

            {/* Moderator Routes */}
            <Route
              path="/moderator"
              element={
                <ProtectedRoute allowedRoles={['moderator', 'superadmin']}>
                  <StaffLayout mode="moderator" />
                </ProtectedRoute>
              }
            >
              <Route index element={<Navigate to="/moderator/dashboard" replace />} />
              <Route path="dashboard" element={<ModeratorDashboard />} />
              <Route path="approvals" element={<PendingApprovalsPage />} />
              <Route path="verifications" element={<CompletionVerificationPage />} />
              <Route path="reports" element={<ReportedTasksPage />} />
              <Route path="tasks" element={<ModeratorTaskManagementPage />} />
              <Route path="tasks/:id" element={<TaskDetailPage />} />
              <Route path="history" element={<ModerationHistoryPage />} />
              <Route path="security" element={<SecuritySettingsPage />} />
            </Route>

            {/* SuperAdmin Routes */}
            <Route
              path="/admin"
              element={
                <ProtectedRoute allowedRoles={['superadmin']}>
                  <StaffLayout mode="admin" />
                </ProtectedRoute>
              }
            >
              <Route index element={<Navigate to="/admin/dashboard" replace />} />
              <Route path="dashboard" element={<AdminDashboard />} />
              <Route path="students" element={<StudentManagementPage />} />
              <Route path="moderators" element={<ModeratorManagementPage />} />
              <Route path="tasks" element={<AdminTaskManagementPage />} />
              <Route path="tasks/:id" element={<TaskDetailPage />} />
              <Route path="categories" element={<CategoryManagementPage />} />
              <Route path="partners" element={<PartnerManagementPage />} />
              <Route path="rewards" element={<RewardManagementPage />} />
              <Route path="points" element={<PointsManagementPage />} />
              <Route path="security" element={<SecurityDashboardPage />} />
              <Route path="security-settings" element={<SecuritySettingsPage />} />
              <Route path="activity-logs" element={<ActivityLogsPage />} />
              <Route path="settings" element={<PlatformSettingsPage />} />
            </Route>

            {/* Fallback */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
