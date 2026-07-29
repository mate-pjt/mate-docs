# Airflow zero-length dynamic mapping과 trigger rule

## 문제

Airflow dynamic task mapping의 입력이 빈 목록이면 mapped task는 성공이 아니라 `SKIPPED`가 된다. 이 task를 기다리는 downstream이 기본 `all_success`를 사용하면, 다른 upstream이 성공했더라도 downstream까지 `SKIPPED`될 수 있다.

```text
첫 페이지 task: SUCCESS
나머지 페이지 mapped task: SKIPPED (입력 0개)
downstream: ALL_SUCCESS 불충족 -> SKIPPED
```

페이지 수집처럼 “필수 작업 하나는 성공했고 선택적인 mapped 작업은 없을 수 있는” 흐름에서는 `none_failed_min_one_success`가 의도에 맞다. 실제 upstream 실패는 막고, zero-length map의 정상적인 `SKIPPED`는 허용한다.

## 재발 방지 원칙

- dynamic mapping downstream을 설계할 때 입력 0개 상태를 반드시 포함한다.
- `all_success`를 그대로 사용하기 전에 `SKIPPED`가 정상 상태인지 확인한다.
- 실패를 우회하지 않도록 최소 한 개 성공과 실패 0개를 함께 요구한다.
- DAG shape 테스트에 trigger rule을 고정하고, zero-length map 경계를 회귀 테스트한다.
