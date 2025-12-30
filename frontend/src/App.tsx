import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import LeadList from './pages/LeadList';
import LeadEdit from './pages/LeadEdit';
import LeadGenerator from './pages/LeadGenerator';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';

function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/leads" element={<LeadList />} />
          <Route path="/leads/:id" element={<LeadEdit />} />
          <Route path="/generator" element={<LeadGenerator />} />
        </Routes>
      </Layout>
    </Router>
  );
}

export default App;
