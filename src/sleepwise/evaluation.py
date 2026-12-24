"""Risk levels and errors by group."""

import numpy as np
import pandas as pd


def risk_level(score, low, high):
    """Return 0 for low, 1 for medium and 2 for high risk."""
    return np.digitize(score, [low, high])


def groups(df):
    """Masks for sex, age and BMI groups."""
    return {
        "Women": df.sex_male == 0,
        "Men": df.sex_male == 1,
        "Age 18-30": df.age <= 30,
        "Age 31-45": df.age.between(31, 45),
        "Age 46-60": df.age >= 46,
        "BMI below 25": df.bmi < 25,
        "BMI 25-30": (df.bmi >= 25) & (df.bmi < 30),
        "BMI 30+": df.bmi >= 30,
    }


def group_table(train, y_train, pred_train, folds, test, y_test, pred_test, metric):
    """Metric in every group: mean and std over the validation folds, and the test set."""
    test_masks = groups(test)
    rows = []
    for name, mask in groups(train).items():
        scores = []
        for _, val in folds:
            idx = val[mask.values[val]]
            scores.append(metric(y_train[idx], pred_train[idx]))
        m = test_masks[name].values
        rows.append(
            {
                "group": name,
                "cv_mean": np.mean(scores),
                "cv_std": np.std(scores),
                "test": metric(y_test[m], pred_test[m]),
                "test_people": int(m.sum()),
            }
        )
    return pd.DataFrame(rows).set_index("group")
