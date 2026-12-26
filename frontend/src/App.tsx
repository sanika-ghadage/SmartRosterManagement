import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./contexts/AuthContext";
import { ToastProvider } from "./contexts/ToastContext";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { Layout } from "./components/Layout";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { EmployeesPage } from "./pages/EmployeesPage";
import { EmployeeDetailPage } from "./pages/EmployeeDetailPage";
import { PodsPage } from "./pages/PodsPage";
import { BrandsPage } from "./pages/BrandsPage";
import { ProcessesPage } from "./pages/ProcessesPage";
import { AssignmentsPage } from "./pages/AssignmentsPage";
import { LeavesPage } from "./pages/LeavesPage";
import { HolidaysPage } from "./pages/HolidaysPage";
import { RosterCalendarPage } from "./pages/RosterCalendarPage";
import { ConflictsPage } from "./pages/ConflictsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route element={<ProtectedRoute />}>
                <Route element={<Layout />}>
                  <Route index element={<DashboardPage />} />
                  <Route path="/employees" element={<EmployeesPage />} />
                  <Route path="/employees/:id" element={<EmployeeDetailPage />} />
                  <Route path="/pods" element={<PodsPage />} />
                  <Route path="/brands" element={<BrandsPage />} />
                  <Route path="/processes" element={<ProcessesPage />} />
                  <Route path="/assignments" element={<AssignmentsPage />} />
                  <Route path="/leaves" element={<LeavesPage />} />
                  <Route path="/holidays" element={<HolidaysPage />} />
                  <Route path="/roster" element={<RosterCalendarPage />} />
                  <Route path="/conflicts" element={<ConflictsPage />} />
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                </Route>
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

export default App;
