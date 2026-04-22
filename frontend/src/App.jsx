import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Navbar from './components/Navbar';
import Dashboard from './pages/Dashboard';
import IssueDetail from './pages/IssueDetail';
import TeamAssignments from './pages/TeamAssignments';

function App() {
  return (
    <Router>
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/issue/:id" element={<IssueDetail />} />
          <Route path="/team" element={<TeamAssignments />} />
        </Routes>
      </div>
    </Router>
  );
}

export default App;
