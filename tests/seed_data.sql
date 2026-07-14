-- ============================================================
-- 多智能体信贷审核平台 — 种子数据
-- ============================================================
-- 4 个典型信贷案例覆盖不同资信状况

-- 张三：高收入、高信用、高首付 → 批准倾向
INSERT INTO loan_applications (
    applicant_name, age, annual_income, employment_status, work_years,
    loan_amount, loan_purpose, credit_score, existing_debt, down_payment, created_at
) VALUES (
    '张三', 35, 800000.0, '受雇', 8,
    2000000.0, '购房', 780, 500000.0, 800000.0, datetime('now')
);

-- 李四：低收入、低信用 → 拒绝倾向
INSERT INTO loan_applications (
    applicant_name, age, annual_income, employment_status, work_years,
    loan_amount, loan_purpose, credit_score, existing_debt, down_payment, created_at
) VALUES (
    '李四', 28, 80000.0, '受雇', 2,
    500000.0, '消费', 580, 200000.0, 50000.0, datetime('now')
);

-- 王五：自雇、中收入、中信用 → 人工审核倾向
INSERT INTO loan_applications (
    applicant_name, age, annual_income, employment_status, work_years,
    loan_amount, loan_purpose, credit_score, existing_debt, down_payment, created_at
) VALUES (
    '王五', 42, 300000.0, '自雇', 5,
    1000000.0, '购车', 680, 400000.0, 200000.0, datetime('now')
);

-- 赵六：退休、高资产 → 边界案例（退休收入低，但有资产）
INSERT INTO loan_applications (
    applicant_name, age, annual_income, employment_status, work_years,
    loan_amount, loan_purpose, credit_score, existing_debt, down_payment, created_at
) VALUES (
    '赵六', 60, 150000.0, '退休', 0,
    300000.0, '消费', 720, 50000.0, 100000.0, datetime('now')
);
