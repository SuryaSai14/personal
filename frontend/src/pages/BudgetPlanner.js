import React, { useState, useEffect } from 'react';
import axios from 'axios';
import Layout from '../components/Layout';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Progress } from '@/components/ui/progress';
import { Plus, TrendingUp, Wallet, PieChart as PieChartIcon } from 'lucide-react';
import { toast } from 'sonner';

const API_URL = `${process.env.REACT_APP_BACKEND_URL}/api`;

const BudgetPlanner = () => {
  const [budgets, setBudgets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [newBudget, setNewBudget] = useState({
    category: '',
    monthly_limit: '',
    month: new Date().toISOString().slice(0, 7)
  });

  useEffect(() => {
    fetchData();

    const handleUpdate = () => fetchData();
    window.addEventListener('expense_updated', handleUpdate);
    window.addEventListener('budget_updated', handleUpdate);

    return () => {
      window.removeEventListener('expense_updated', handleUpdate);
      window.removeEventListener('budget_updated', handleUpdate);
    };
  }, []);

  const fetchData = async () => {
    try {
      const [budgetsRes, categoriesRes, expensesRes] = await Promise.all([
        axios.get(`${API_URL}/budgets`),
        axios.get(`${API_URL}/categories`),
        axios.get(`${API_URL}/expenses`)
      ]);
      setBudgets(budgetsRes.data);
      setCategories(categoriesRes.data);
      setExpenses(expensesRes.data);
    } catch (error) {
      console.error('Error fetching data:', error);
      toast.error('Failed to load budget data');
    } finally {
      setLoading(false);
    }
  };

  const handleAddBudget = async (e) => {
    e.preventDefault();
    try {
      await axios.post(`${API_URL}/budgets`, {
        ...newBudget,
        monthly_limit: parseFloat(newBudget.monthly_limit)
      });
      toast.success('Budget created successfully!');
      setDialogOpen(false);
      setNewBudget({ category: '', monthly_limit: '', month: new Date().toISOString().slice(0, 7) });
      fetchData();
    } catch (error) {
      const message = error.response?.data?.detail || 'Failed to create budget';
      toast.error(message);
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0
    }).format(amount);
  };

  const getBudgetSpending = (category) => {
    const currentMonth = new Date().toISOString().slice(0, 7);
    const categoryExpenses = expenses.filter(exp => {
      const expMonth = new Date(exp.date).toISOString().slice(0, 7);
      return exp.category === category && expMonth === currentMonth;
    });
    return categoryExpenses.reduce((sum, exp) => sum + exp.amount, 0);
  };

  const totalBudget = budgets.reduce((sum, b) => sum + b.monthly_limit, 0);
  const totalSpent = budgets.reduce((sum, b) => sum + getBudgetSpending(b.category), 0);
  const remaining = totalBudget - totalSpent;

  if (loading) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-full">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="p-6 space-y-6" data-testid="budget-planner-page">
        {/* Header */}
        <div className="flex justify-between items-center">
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Budget Planner</h1>
            <p className="text-gray-600 mt-1">Monitor and manage your monthly budgets</p>
          </div>
          <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
            <DialogTrigger asChild>
              <Button className="bg-blue-600 hover:bg-blue-700" data-testid="add-budget-button">
                <Plus className="w-4 h-4 mr-2" />
                Add Budget
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create New Budget</DialogTitle>
              </DialogHeader>
              <form onSubmit={handleAddBudget} className="space-y-4 mt-4">
                <div className="space-y-2">
                  <Label>Category</Label>
                  <Select
                    value={newBudget.category}
                    onValueChange={(value) => setNewBudget({ ...newBudget, category: value })}
                    required
                  >
                    <SelectTrigger data-testid="budget-category-select">
                      <SelectValue placeholder="Select category" />
                    </SelectTrigger>
                    <SelectContent>
                      {categories.map((cat) => (
                        <SelectItem key={cat.id} value={cat.name}>
                          {cat.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>Monthly Limit</Label>
                  <div className="relative">
                    <span className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-500">₹</span>
                    <Input
                      type="number"
                      step="100"
                      placeholder="0.00"
                      value={newBudget.monthly_limit}
                      onChange={(e) => setNewBudget({ ...newBudget, monthly_limit: e.target.value })}
                      className="pl-8"
                      required
                      data-testid="budget-limit-input"
                    />
                  </div>
                </div>
                <Button type="submit" className="w-full bg-blue-600 hover:bg-blue-700" data-testid="submit-budget-button">
                  Create Budget
                </Button>
              </form>
            </DialogContent>
          </Dialog>
        </div>

        {/* Summary Cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
          <Card className="p-6 bg-gradient-to-br from-blue-50 to-indigo-50 border-blue-200" data-testid="total-budget-card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600 mb-1">Total Budget</p>
                <p className="text-2xl font-bold text-gray-900">{formatCurrency(totalBudget)}</p>
              </div>
              <div className="w-12 h-12 bg-blue-500 rounded-xl flex items-center justify-center">
                <PieChartIcon className="w-6 h-6 text-white" />
              </div>
            </div>
          </Card>

          <Card className="p-6 bg-gradient-to-br from-red-50 to-rose-50 border-red-200" data-testid="total-spent-card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600 mb-1">Total Spent</p>
                <p className="text-2xl font-bold text-gray-900">{formatCurrency(totalSpent)}</p>
                <p className="text-xs text-gray-600 mt-1">{totalBudget > 0 ? `${((totalSpent / totalBudget) * 100).toFixed(0)}% of budget` : '0%'}</p>
              </div>
              <div className="w-12 h-12 bg-red-500 rounded-xl flex items-center justify-center">
                <Wallet className="w-6 h-6 text-white" />
              </div>
            </div>
          </Card>

          <Card className="p-6 bg-gradient-to-br from-green-50 to-emerald-50 border-green-200" data-testid="remaining-card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600 mb-1">Remaining</p>
                <p className="text-2xl font-bold text-gray-900">{formatCurrency(remaining)}</p>
                <p className="text-xs text-gray-600 mt-1">{totalBudget > 0 ? `${((remaining / totalBudget) * 100).toFixed(0)}% available` : '0%'}</p>
              </div>
              <div className="w-12 h-12 bg-green-500 rounded-xl flex items-center justify-center">
                <TrendingUp className="w-6 h-6 text-white" />
              </div>
            </div>
          </Card>

          <Card className="p-6 bg-gradient-to-br from-purple-50 to-violet-50 border-purple-200" data-testid="categories-card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600 mb-1">Categories</p>
                <p className="text-2xl font-bold text-gray-900">{budgets.length}</p>
                <p className="text-xs text-gray-600 mt-1">Active budgets</p>
              </div>
              <div className="w-12 h-12 bg-purple-500 rounded-xl flex items-center justify-center">
                <PieChartIcon className="w-6 h-6 text-white" />
              </div>
            </div>
          </Card>
        </div>

        {/* Budget Categories */}
        <div>
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Budget Categories</h2>
          {budgets.length === 0 ? (
            <Card className="p-12 text-center" data-testid="no-budgets">
              <Wallet className="w-16 h-16 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-semibold text-gray-900 mb-2">No Budgets Yet</h3>
              <p className="text-gray-600 mb-4">Create your first budget to start tracking your spending</p>
              <Button onClick={() => setDialogOpen(true)} className="bg-blue-600 hover:bg-blue-700">
                <Plus className="w-4 h-4 mr-2" />
                Add Budget
              </Button>
            </Card>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {budgets.map((budget) => {
                const spent = getBudgetSpending(budget.category);
                const percentage = (spent / budget.monthly_limit) * 100;
                const isOverBudget = spent > budget.monthly_limit;
                const lastExpense = expenses
                  .filter(exp => exp.category === budget.category)
                  .sort((a, b) => new Date(b.date) - new Date(a.date))[0];

                return (
                  <Card key={budget.id} className="p-6 budget-card" data-testid={`budget-${budget.category}`}>
                    <div className="flex items-center justify-between mb-4">
                      <h3 className="text-lg font-semibold text-gray-900">{budget.category}</h3>
                    </div>

                    <div className="space-y-3">
                      <div>
                        <div className="flex justify-between text-sm mb-2">
                          <span className="text-gray-600">Monthly Budget</span>
                          <span className="font-semibold text-gray-900">{formatCurrency(budget.monthly_limit)}</span>
                        </div>
                        <Progress
                          value={Math.min(percentage, 100)}
                          className="h-3"
                          style={{
                            '--progress-background': isOverBudget ? '#ef4444' : '#3b82f6'
                          }}
                        />
                      </div>

                      <div className="flex justify-between items-end">
                        <div>
                          <p className="text-sm text-gray-600">Spent</p>
                          <p className="text-xl font-bold text-gray-900">{formatCurrency(spent)}</p>
                        </div>
                        <div className="text-right">
                          <p className="text-sm text-gray-600">
                            {isOverBudget ? 'Over Budget' : 'Remaining'}
                          </p>
                          <p className={`text-lg font-semibold ${
                            isOverBudget ? 'text-red-600' : 'text-green-600'
                          }`}>
                            {isOverBudget
                              ? formatCurrency(spent - budget.monthly_limit)
                              : formatCurrency(budget.monthly_limit - spent)
                            }
                          </p>
                        </div>
                      </div>

                      <div className="pt-3 border-t">
                        <p className="text-xs text-gray-500 mb-1">Last Expense</p>
                        {lastExpense ? (
                          <div className="flex justify-between items-center">
                            <p className="text-sm text-gray-700 font-medium truncate">{lastExpense.title}</p>
                            <p className="text-sm font-semibold text-gray-900">{formatCurrency(lastExpense.amount)}</p>
                          </div>
                        ) : (
                          <p className="text-sm text-gray-500">No expenses yet</p>
                        )}
                      </div>

                      <div className="text-center pt-2">
                        <span className={`text-sm font-semibold ${
                          percentage >= 100 ? 'text-red-600' :
                          percentage >= 75 ? 'text-orange-600' :
                          'text-green-600'
                        }`}>
                          {percentage.toFixed(0)}% used
                        </span>
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
};

export default BudgetPlanner;