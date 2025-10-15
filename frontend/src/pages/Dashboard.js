import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import Layout from '../components/Layout';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { TrendingUp, TrendingDown, Wallet, PiggyBank, Plus } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from 'recharts';
import { toast } from 'sonner';
import { startOfDay, startOfWeek, startOfMonth, subDays, subWeeks, subMonths } from 'date-fns';

const API_URL = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Dashboard = () => {
  const navigate = useNavigate();
  const [analytics, setAnalytics] = useState(null);
  const [expenses, setExpenses] = useState([]);
  const [income, setIncome] = useState([]);
  const [loading, setLoading] = useState(true);
  const [seedLoading, setSeedLoading] = useState(false);
  const [timeFilter, setTimeFilter] = useState('today');

  const fetchData = useCallback(async () => {
    try {
      const [analyticsRes, expensesRes, incomeRes] = await Promise.all([
        axios.get(`${API_URL}/analytics/dashboard`),
        axios.get(`${API_URL}/expenses`),
        axios.get(`${API_URL}/income`)
      ]);

      setAnalytics(analyticsRes.data);
      setExpenses(expensesRes.data);
      setIncome(incomeRes.data);
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
      toast.error('Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();

    // Real-time updates
    const handleUpdate = () => {
      fetchData();
      toast.success('Dashboard updated with latest data!');
    };
    
    window.addEventListener('expense_updated', handleUpdate);
    window.addEventListener('income_updated', handleUpdate);
    window.addEventListener('budget_updated', handleUpdate);

    return () => {
      window.removeEventListener('expense_updated', handleUpdate);
      window.removeEventListener('income_updated', handleUpdate);
      window.removeEventListener('budget_updated', handleUpdate);
    };
  }, [fetchData]);

  const handleSeedData = async () => {
    setSeedLoading(true);
    try {
      await axios.post(`${API_URL}/seed-data`);
      toast.success('Demo data added successfully!');
      fetchData();
    } catch (error) {
      const message = error.response?.data?.detail || 'Failed to add demo data';
      toast.error(message);
    } finally {
      setSeedLoading(false);
    }
  };

  const getFilteredData = () => {
    let startDate;
    const now = new Date();

    switch (timeFilter) {
      case 'today':
        startDate = startOfDay(now);
        break;
      case 'week':
        startDate = startOfWeek(now);
        break;
      case 'month':
        startDate = startOfMonth(now);
        break;
      case 'all':
        startDate = new Date(0);
        break;
      default:
        startDate = startOfDay(now);
    }

    const filteredExpenses = expenses.filter(exp => new Date(exp.date) >= startDate);
    const filteredIncome = income.filter(inc => new Date(inc.date) >= startDate);

    const totalIncome = filteredIncome.reduce((sum, inc) => sum + inc.amount, 0);
    const totalExpenses = filteredExpenses.reduce((sum, exp) => sum + exp.amount, 0);

    const categoryBreakdown = {};
    filteredExpenses.forEach(exp => {
      categoryBreakdown[exp.category] = (categoryBreakdown[exp.category] || 0) + exp.amount;
    });

    return {
      totalIncome,
      totalExpenses,
      netSavings: totalIncome - totalExpenses,
      expenseCount: filteredExpenses.length,
      categoryBreakdown,
      recentExpenses: filteredExpenses.slice(0, 5)
    };
  };

  if (loading) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-full">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
        </div>
      </Layout>
    );
  }

  const hasData = expenses.length > 0;
  const filteredData = getFilteredData();

  const categoryData = Object.entries(filteredData.categoryBreakdown)
    .map(([name, value]) => ({ name, value: Math.round(value) }))
    .sort((a, b) => b.value - a.value);

  const COLORS = ['#10b981', '#f59e0b', '#3b82f6', '#8b5cf6', '#ef4444', '#06b6d4'];

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0
    }).format(amount);
  };

  return (
    <Layout>
      <div className="p-6 space-y-6" data-testid="dashboard-page">
        {/* Header */}
        <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
            <p className="text-gray-600 mt-1">Welcome back! Here's your financial overview</p>
          </div>
          <div className="flex gap-3">
            <Select value={timeFilter} onValueChange={setTimeFilter}>
              <SelectTrigger className="w-40" data-testid="time-filter">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="today">Today</SelectItem>
                <SelectItem value="week">This Week</SelectItem>
                <SelectItem value="month">This Month</SelectItem>
                <SelectItem value="all">All Time</SelectItem>
              </SelectContent>
            </Select>
            <Button
              onClick={() => navigate('/add-expense')}
              className="bg-blue-600 hover:bg-blue-700 text-white"
              data-testid="add-expense-button"
            >
              <Plus className="w-4 h-4 mr-2" />
              Add Expense
            </Button>
          </div>
        </div>

        {/* Empty State */}
        {!hasData && (
          <Card className="p-12 text-center border-2 border-dashed" data-testid="empty-state">
            <div className="max-w-md mx-auto">
              <Wallet className="w-16 h-16 text-gray-400 mx-auto mb-4" />
              <h3 className="text-xl font-semibold text-gray-900 mb-2">No Data Yet</h3>
              <p className="text-gray-600 mb-6">Start tracking your expenses or load demo data to see your dashboard</p>
              <div className="flex gap-3 justify-center">
                <Button onClick={handleSeedData} disabled={seedLoading} className="bg-blue-600 hover:bg-blue-700" data-testid="load-demo-button">
                  {seedLoading ? 'Loading...' : 'Load Demo Data'}
                </Button>
                <Button onClick={() => navigate('/add-expense')} variant="outline" data-testid="add-first-expense-button">
                  Add First Expense
                </Button>
              </div>
            </div>
          </Card>
        )}

        {/* Stats Cards */}
        {hasData && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <Card className="p-6 bg-gradient-to-br from-green-50 to-emerald-50 border-green-200" data-testid="income-card">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600 mb-1">Total Income</p>
                    <p className="text-2xl font-bold text-gray-900">{formatCurrency(filteredData.totalIncome)}</p>
                  </div>
                  <div className="w-12 h-12 bg-green-500 rounded-xl flex items-center justify-center">
                    <TrendingUp className="w-6 h-6 text-white" />
                  </div>
                </div>
              </Card>

              <Card className="p-6 bg-gradient-to-br from-red-50 to-rose-50 border-red-200" data-testid="expenses-card">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600 mb-1">Total Expenses</p>
                    <p className="text-2xl font-bold text-gray-900">{formatCurrency(filteredData.totalExpenses)}</p>
                  </div>
                  <div className="w-12 h-12 bg-red-500 rounded-xl flex items-center justify-center">
                    <TrendingDown className="w-6 h-6 text-white" />
                  </div>
                </div>
              </Card>

              <Card className="p-6 bg-gradient-to-br from-blue-50 to-indigo-50 border-blue-200" data-testid="savings-card">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600 mb-1">Net Savings</p>
                    <p className="text-2xl font-bold text-gray-900">{formatCurrency(filteredData.netSavings)}</p>
                  </div>
                  <div className="w-12 h-12 bg-blue-500 rounded-xl flex items-center justify-center">
                    <PiggyBank className="w-6 h-6 text-white" />
                  </div>
                </div>
              </Card>

              <Card className="p-6 bg-gradient-to-br from-purple-50 to-violet-50 border-purple-200" data-testid="count-card">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600 mb-1">Transactions</p>
                    <p className="text-2xl font-bold text-gray-900">{filteredData.expenseCount}</p>
                  </div>
                  <div className="w-12 h-12 bg-purple-500 rounded-xl flex items-center justify-center">
                    <Wallet className="w-6 h-6 text-white" />
                  </div>
                </div>
              </Card>
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Category Breakdown */}
              <Card className="p-6" data-testid="category-chart">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Spending by Category</h3>
                {categoryData.length > 0 ? (
                  <ResponsiveContainer width="100%" height={300}>
                    <PieChart>
                      <Pie
                        data={categoryData}
                        cx="50%"
                        cy="50%"
                        labelLine={false}
                        label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                        outerRadius={80}
                        fill="#8884d8"
                        dataKey="value"
                      >
                        {categoryData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(value) => formatCurrency(value)} />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-64 flex items-center justify-center text-gray-500">
                    No category data available for selected period
                  </div>
                )}
              </Card>

              {/* Recent Expenses */}
              <Card className="p-6" data-testid="recent-expenses">
                <div className="flex justify-between items-center mb-4">
                  <h3 className="text-lg font-semibold text-gray-900">Recent Expenses</h3>
                  <Button variant="ghost" size="sm" onClick={() => navigate('/history')} data-testid="view-all-button">
                    View All
                  </Button>
                </div>
                <div className="space-y-3">
                  {filteredData.recentExpenses.map((expense) => (
                    <div key={expense.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg" data-testid={`expense-item-${expense.id}`}>
                      <div className="flex-1">
                        <p className="font-medium text-gray-900">{expense.title}</p>
                        <p className="text-sm text-gray-600">{expense.category}</p>
                      </div>
                      <p className="font-semibold text-gray-900">{formatCurrency(expense.amount)}</p>
                    </div>
                  ))}
                  {filteredData.recentExpenses.length === 0 && (
                    <div className="text-center py-8 text-gray-500">No expenses for selected period</div>
                  )}
                </div>
              </Card>
            </div>
          </>
        )}
      </div>
    </Layout>
  );
};

export default Dashboard;