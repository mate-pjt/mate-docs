# Airflow zero-length dynamic mapping과 trigger rule

## 문제 상황

Dynamic task mapping의 입력이 빈 목록일 수 있는 DAG에서 mapped task의 downstream이 기본 trigger rule인 `all_success`를 사용한다. 처리할 항목이 0개인 정상 실행인데도 downstream 집계나 완료 처리가 실행되지 않는다.

## 영향

- 정상적인 0건 응답이 DAG의 미완료 또는 누락처럼 보인다.
- 완료 상태, 집계, 알림 같은 downstream side effect가 남지 않는다.
- 운영자가 외부 API나 scheduler 장애로 오인해 불필요하게 재실행할 수 있다.

## 근본 원인

Airflow는 길이가 0인 map에서 mapped task instance를 실행하지 않고 task를 `SKIPPED`로 처리한다. `all_success`는 모든 upstream이 `SUCCESS`여야 하므로 정상적인 `SKIPPED`도 허용하지 않는다.

```text
필수 upstream       SUCCESS
선택 mapped task    SKIPPED (입력 0개)
all_success task    SKIPPED
```

여기서 `SKIPPED`는 실패가 아니라 "실행할 항목이 없음"이라는 제어 흐름이다. 하지만 trigger rule이 그 의미를 구분하지 못하면 downstream까지 skip이 전파된다.

## 찾는 법

1. DAG graph에서 downstream의 모든 upstream과 trigger rule을 확인한다.
2. 실패한 task만 찾지 말고 `SKIPPED` task와 map length를 함께 확인한다.
3. 입력을 만드는 task의 반환값이 빈 목록일 수 있는지 확인한다.
4. 빈 목록, 항목 1개, mapped task 1개 실패를 각각 실행해 downstream 상태를 비교한다.

## 재발 방지

- 빈 map이 정상인 fan-in task에는 실패가 하나도 없고 성공이 하나 이상일 때 실행되는 `none_failed_min_one_success`를 고려한다.
- 단순히 downstream을 실행시키기 위해 `all_done`을 사용하지 않는다. 실제 upstream 실패까지 통과시킬 수 있다.
- 필수 upstream과 선택 mapped upstream의 의미를 DAG 코드와 테스트에 드러낸다.
- DAG shape 테스트에는 trigger rule을, 실행 시나리오에는 0개·1개·일부 실패 경계를 포함한다.
- 0건을 성공으로 처리한 뒤에도 완료 상태나 집계가 실제로 기록되는지 확인한다.
