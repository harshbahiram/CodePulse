import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import NewScan from "./pages/NewScan";
import Progress from "./pages/Progress";
import Report from "./pages/Report";
import ReportOverview from "./pages/ReportOverview";
import Intelligence from "./pages/Intelligence";
import Analysis from "./pages/Analysis";
import Recommendations from "./pages/Recommendations";
import History from "./pages/History";
import Settings from "./pages/Settings";
import Shell from "./components/Shell";
import Guard from "./components/Guard";
import Account from "./pages/Account";
import Services from "./components/Services";
import "./App.css";

export default function App() {
  return <BrowserRouter><Routes>
    <Route path="login" element={<Account key="login" />} />
    <Route path="register" element={<Account key="register" register />} />
    <Route element={<Guard />}><Route element={<Shell />}>
    <Route index element={<Dashboard />} />
    <Route path="scans/new" element={<NewScan />} />
    <Route path="history" element={<History />} />
    <Route path="settings" element={<Settings />} />
    <Route path="scans/:id" element={<Progress />} />
    <Route path="scans/:id/report" element={<Report />}><Route index element={<ReportOverview />} />
      <Route path="intelligence" element={<Intelligence />} />
      <Route path="quality" element={<Analysis key="quality" category="code_quality" />} />
      <Route path="security" element={<Analysis key="security" category="security" />} />
      <Route path="architecture" element={<Analysis key="architecture" category="architecture" />} />
      <Route path="performance" element={<Analysis key="performance" category="performance" />} />
      <Route path="recommendations" element={<Recommendations />} />
    </Route>
    <Route path="system" element={<><header className="page-head"><h1>System status</h1></header><Services /></>} />
    <Route path="*" element={<><h1>Page unavailable</h1><Link to="/">Return to overview</Link></>} />
  </Route></Route></Routes></BrowserRouter>;
}
