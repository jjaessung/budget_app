# 파일 기반 가계부

터미널에서 수입과 지출을 기록하고, 검색·월별 요약·예산 관리를 할 수 있는 Python 프로그램입니다. 입력한 데이터는 파일로 저장되어 다음 실행에서도 유지됩니다.

**실행 환경:** Python 3.10 이상 · 표준 라이브러리만 사용 · 별도 패키지 설치 불필요

[실행 방법](#실행-방법) · [기능 목록](#기능-한눈에-보기) · [명령 예제](#자주-쓰는-명령) · [CSV](#csv-스키마와-처리-정책) · [백업·복원](#백업과-복원)

## 기능 한눈에 보기

| 기능 | 할 수 있는 일 | 명령 |
| --- | --- | --- |
| 거래 기록 | 수입·지출 추가, 수정, 삭제 | `add`, `update`, `delete` |
| 거래 조회 | 최신순 목록과 출력 건수 지정 | `list` |
| 조건 검색 | 기간·카테고리·수입/지출·메모·태그 검색 | `search` |
| 월별 요약 | 총수입·총지출·잔액과 지출 상위 카테고리 확인 | `summary` |
| 예산 관리 | 월 예산 설정·조회, 요약에서 사용률·초과 경고 확인 | `budget set`, `budget show` |
| 카테고리 관리 | 카테고리 등록·목록·삭제 | `category add/list/remove` |
| CSV 교환 | 기존 내역 가져오기, 월·기간별 내역 내보내기 | `import`, `export` |
| 백업 | 저장 파일을 ZIP으로 보관 | `backup` |
| 반복 내역 | 월급·월세 등의 규칙 등록과 지정 월 거래 생성 | `recurring add/list/remove/generate` |

## 실행 방법

### 1. 터미널에서 프로젝트 폴더로 이동

VS Code에서는 **터미널 → 새 터미널**을 열고 아래 명령을 실행합니다. 이미 이 프로젝트 폴더에서 터미널을 열었다면 폴더 이동은 생략해도 됩니다.

```powershell
Set-Location -LiteralPath 'C:\Users\kimja\OneDrive\문서\codyssey\python_git_advanced\deposit_system'
python --version
python -m budget_app --help
```

Python 버전이 3.10 이상인지 확인합니다. 이후 명령도 `README.md`와 `budget_app` 폴더가 있는 이 위치에서 실행합니다.

### 2. 첫 거래 입력

```powershell
python -m budget_app add
```

안내가 나오면 한 항목씩 입력하고 Enter를 누릅니다.

```text
날짜(YYYY-MM-DD): 2024-01-15
타입(income/expense): expense
카테고리: food
금액(양수 정수): 15000
메모(선택): 점심
태그(쉼표 구분, 없으면 엔터): meal,lunch
[저장 완료] id=자동으로 생성된 거래 ID
```

- `income`은 수입, `expense`는 지출입니다.
- 처음에는 `food`, `transport`, `rent`, `salary`, `etc` 카테고리를 사용할 수 있습니다.
- 금액은 쉼표 없이 입력합니다. 예: `15000`
- 메모와 태그가 없으면 Enter를 누릅니다.
- 저장된 ID는 거래 수정·삭제에 사용합니다.

### 3. 저장된 내역과 월별 요약 확인

```powershell
# 최근 거래 최대 10건 확인
python -m budget_app list --limit 10

# 2024년 1월 수입·지출·잔액 확인
python -m budget_app summary --month 2024-01
```

요약의 월은 실제로 입력한 거래의 월에 맞춥니다. 명령이 끝나면 터미널로 돌아오며, 다음 명령에서도 같은 저장 폴더의 데이터를 자동으로 불러옵니다.

### 4. 필요한 명령의 도움말 확인

```powershell
python -m budget_app search --help
python -m budget_app update --help
python -m budget_app budget set --help
```

모든 명령과 하위 명령에서 `--help`를 사용할 수 있습니다. 도움말만 조회하면 데이터 파일은 생성되지 않습니다.

## 예제 데이터로 연습하기

직접 입력하는 대신 제공된 CSV 3건을 가져와 연습할 수 있습니다. 아래 명령은 `sample_data`를 저장 위치로 사용합니다.

```powershell
python -m budget_app --data-dir ./sample_data import --from ./examples/import.csv
python -m budget_app --data-dir ./sample_data list --limit 3
python -m budget_app --data-dir ./sample_data summary --month 2024-01 --top 3
```

예제를 한 번 가져온 뒤 2024년 1월 요약은 수입 **3,000,000원**, 지출 **15,000원**, 잔액 **2,985,000원**입니다. 같은 CSV를 다시 가져오면 거래가 추가됩니다.

**저장 위치 선택:** `--data-dir`를 생략하면 현재 작업 폴더의 `./data`를 사용합니다. 연습용 데이터를 계속 사용하려면 모든 명령에서 `python -m budget_app` 바로 다음에 `--data-dir ./sample_data`를 넣습니다.

## 자주 쓰는 명령

아래 예시는 기본 저장 폴더 `./data`를 사용합니다. 옵션은 `--`로 시작하는 전체 이름을 입력합니다.

### 거래 목록과 검색

```powershell
# 목록: 기본 20건, --limit로 건수 변경
python -m budget_app list
python -m budget_app list --limit 5

# 기간으로 검색
python -m budget_app search --from 2024-01-01 --to 2024-01-31

# 카테고리와 거래 타입으로 검색
python -m budget_app search --category food --type expense

# 메모 키워드와 태그로 검색
python -m budget_app search --q '점심' --tag meal
```

검색 옵션은 함께 사용할 수 있으며, 지정한 조건을 모두 만족하는 거래가 출력됩니다. 메모는 부분 일치, 태그는 항목 전체 일치로 검색합니다.

### 거래 수정과 삭제

먼저 `list`에서 **전체 거래 ID**를 복사하고 아래 변수 값에 넣습니다.

```powershell
$transactionId = 'list에서 확인한 전체 ID'

# 금액과 메모 수정
python -m budget_app update --id $transactionId --amount 18000 --memo '점심 변경'

# 메모와 태그 비우기
python -m budget_app update --id $transactionId --memo= --tags=

# 거래 삭제
python -m budget_app delete --id $transactionId
```

수정 가능한 필드는 `--date`, `--type`, `--category`, `--amount`, `--memo`, `--tags`입니다. 지정한 필드만 변경됩니다. `--memo= --tags=`는 Windows PowerShell에서 빈 값을 전달하는 방법입니다.

### 월별 요약과 예산

```powershell
# 월 예산 설정 또는 변경
python -m budget_app budget set --month 2024-01 --amount 500000

# 설정한 예산 조회
python -m budget_app budget show --month 2024-01

# 수입·지출·잔액, 지출 상위 3개 카테고리와 예산 사용률 확인
python -m budget_app summary --month 2024-01 --top 3
```

지출이 예산을 초과하면 요약에 경고가 표시됩니다. 예산을 설정하지 않아도 월별 수입·지출 요약을 확인할 수 있습니다.

### 카테고리 관리

```powershell
python -m budget_app category list
python -m budget_app category add
python -m budget_app category remove
```

추가·삭제할 이름은 명령 실행 후 입력합니다. 거래나 반복 규칙에서 사용하는 카테고리는 삭제할 수 없습니다.

### CSV 가져오기와 내보내기

```powershell
# CSV에서 거래 가져오기
python -m budget_app import --from ./examples/import.csv

# 지정 월의 거래 내보내기
python -m budget_app export --out ./export.csv --month 2024-01

# 지정 기간의 거래 내보내기
python -m budget_app export --out ./period.csv --from 2024-01-01 --to 2024-01-31
```

CSV 작성 형식과 일부 행이 잘못되었을 때의 동작은 아래 **CSV 스키마와 처리 정책**에서 확인할 수 있습니다. 백업과 반복 내역은 각각의 설명에서 명령을 확인하세요.

## 입력·조회 규칙

- 타입은 `income` 또는 `expense`, 금액과 예산은 0보다 큰 정수다. `15000`을 사용하며 `15,000`, `1.5`, `1e3`은 거부한다.
- 날짜는 실제로 존재하는 `YYYY-MM-DD`, 월은 `YYYY-MM` 형식이다. 시작일과 종료일은 양쪽 경계를 포함하며 같은 날짜도 허용한다.
- 최신순은 **거래 날짜 내림차순, 같은 날짜는 ID 문자열 내림차순**이다. 같은 날짜에서 등록 시각 순서를 뜻하지 않는다.
- 카테고리는 앞뒤 공백을 제거하고 대소문자를 구분한다. 거래 또는 반복 규칙에서 사용하는 카테고리는 삭제할 수 없다.
- 메모는 부분 일치, 태그는 항목 전체 일치로 검색하며 대소문자를 구분한다. 검색 기간의 한쪽 경계만 지정할 수도 있다.
- 태그는 쉼표로 나눠 공백·빈 항목을 제거한다. 개별 태그 안에는 쉼표를 넣을 수 없다.
- 잘못된 대화형 입력은 해당 필드를 다시 묻는다. EOF나 Ctrl+C로 취소하면 미완성 거래를 저장하지 않는다.
- 예산 사용률은 `총지출 / 예산 × 100`이다. 지출이 예산보다 클 때만 경고한다. 거래가 없는 달도 설정된 예산과 0% 사용률을 표시한다.
- 목록·검색 결과가 없으면 `데이터 없음`, 예산이 없으면 `예산 미설정`을 안내한다.
- 표에서 긴 카테고리·메모는 열 너비만큼 잘라 표시한다. 원본과 CSV에는 전체 내용을 유지한다. 금액과 ID는 전체를 출력한다.

## 저장 파일과 초기화

정상 명령에서 저장소가 필요해지면 폴더와 없는 파일을 자동 생성한다. 기존 파일은 초기화 때문에 덮어쓰지 않는다. 카테고리 파일이 비어 있으면 `food`, `transport`, `rent`, `salary`, `etc`를 생성한다.

```text
data/
├── transactions.jsonl
├── categories.jsonl
├── budgets.jsonl
├── recurring.jsonl
└── backups/                # backup 실행 시 생성
```

모든 저장 파일은 UTF-8 JSONL이며 **한 줄에 JSON 객체 하나**를 저장한다. 빈 줄은 무시한다. 거래와 예산은 처음에는 빈 파일이다.

| 파일 | 한 줄의 형태 |
| --- | --- |
| `transactions.jsonl` | `{"id":"UUID 문자열","type":"expense","date":"2024-01-15","amount":15000,"category":"food","memo":"점심","tags":["meal"]}` |
| `categories.jsonl` | `{"name":"food"}` |
| `budgets.jsonl` | `{"month":"2024-01","amount":500000}` |
| `recurring.jsonl` | `{"id":"규칙 UUID","day":31,"type":"expense","amount":500000,"category":"rent","memo":"월세","tags":["monthly"]}` |

거래 ID는 UUID4로 생성하고 저장소에서 중복을 확인한다. 반복 거래 ID는 규칙 ID와 월에서 결정적으로 생성한다. 저장된 JSON·필드·UTF-8·정렬 오류를 읽는 도중 발견하면 파일명과 줄 번호를 포함해 중단한다. 손상 행을 조용히 버리거나 원본을 덮어쓰지 않는다. 제한 조회에서는 실제 읽은 구간만 검사한다.

## CSV 스키마와 처리 정책

UTF-8, 헤더 포함 CSV를 사용한다. 가져오기는 UTF-8 BOM도 허용한다. 필수 열과 선택 열은 아래와 같다.

| 열 | 필수 | 형식 |
| --- | --- | --- |
| `date` | Y | `YYYY-MM-DD` |
| `type` | Y | `income` / `expense` |
| `category` | Y | 이미 등록한 카테고리 |
| `amount` | Y | 양수 정수 |
| `memo` | N | 문자열, 생략하거나 빈 값 사용 가능 |
| `tags` | N | 쉼표 구분 문자열, 생략하거나 빈 값 사용 가능 |

```csv
date,type,category,amount,memo,tags
2024-01-15,expense,food,15000,"점심, 커피","meal,lunch"
2024-01-31,income,salary,3000000,급여,payroll
```

쉼표·따옴표·줄바꿈이 들어간 메모는 CSV 인용 규칙을 따른다. 코드가 `csv.DictReader`·`DictWriter`와 `newline=""`를 사용하므로 이러한 내용을 왕복할 수 있다.

- 필수 헤더 누락·중복은 거래를 가져오기 전에 거부한다. 추가 열은 무시하며, 원본 `id`가 있어도 새 ID를 부여한다.
- 잘못된 데이터 행은 줄 번호·원인·힌트를 안내하고 건너뛴다. 유효한 행은 즉시 영구 저장한다. 완료 시 `imported`, `skipped`를 출력하고, 건너뛴 행이 있으면 종료 코드 1을 반환한다.
- CSV 구문·인코딩·파일 오류로 중단하면 그때까지의 처리 건수를 안내한다. 이미 저장한 유효 행은 유지한다. 여러 줄 메모의 행 번호는 해당 CSV 레코드의 마지막 물리적 줄 번호다.
- 같은 CSV 재가져오기는 새 거래를 만든다. 중복 내용을 자동 제거하지 않는다. 부분 성공 후 재실행할 때는 이미 처리된 행을 제외한 파일을 사용한다.
- 내보내기는 `--month` 또는 **`--from`·`--to` 한 쌍** 중 한 가지 방식이 필수다. 두 방식을 혼용할 수 없다. 결과가 없으면 헤더만 저장하고 0건을 안내한다.
- 기존 내보내기 파일은 성공 시 교체한다. 실패하면 기존 파일을 유지한다. 내부 JSONL 저장 파일로 내보내기는 거부한다.

```powershell
python -m budget_app export --out ./period.csv --from 2024-01-01 --to 2024-01-31
```

## 백업과 복원

`backup`은 `data-dir/backups/backup-<시간·오프셋>-<식별자>.zip`에 JSONL 4개를 보관한다. 타임스탬프에는 실행 컴퓨터의 시간대 오프셋을 포함한다. 쓰기를 완료한 후에만 최종 ZIP 경로로 교체한다.

기본 경로의 최신 백업을 **별도 빈 폴더**로 풀고 내용을 확인하는 예시다.

```powershell
python -m budget_app backup
$backupFile = Get-ChildItem -LiteralPath ./data/backups -Filter 'backup-*.zip' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Expand-Archive -LiteralPath $backupFile.FullName -DestinationPath ./restored_data
python -m budget_app --data-dir ./restored_data list
python -m budget_app --data-dir ./restored_data budget show --month 2024-01
```

기존 데이터를 유지한 채 복원본을 확인하고, 이후 사용할 명령에 복원 폴더를 `--data-dir`로 지정한다. 사용자 지정 저장 위치를 사용했다면 백업 경로도 해당 위치로 바꾼다.

## 반복 내역

`recurring add`는 매월 1~31일의 거래 규칙을 등록한다. 날짜가 없는 달에는 말일로 맞춘다. 예를 들어 매월 31일 규칙은 2024년 2월에 29일, 2023년 2월에 28일로 생성된다.

```powershell
python -m budget_app recurring add
python -m budget_app recurring list
python -m budget_app recurring generate --month 2024-02
$ruleId = 'recurring list에서 확인한 전체 규칙 ID'
python -m budget_app recurring remove --id $ruleId
```

자동 생성은 `generate`를 실행할 때 수행한다. 운영체제의 예약 작업을 등록하지 않는다. 같은 규칙·월은 같은 거래 ID를 사용하므로 다시 실행해도 중복 생성하지 않는다. 규칙을 삭제해도 기존 거래는 남는다. 생성된 거래를 직접 삭제한 후 같은 월을 다시 생성하면 해당 거래가 다시 만들어진다. 생성 중 중단되면 재실행으로 남은 규칙을 처리할 수 있다.

## 무엇을 어떻게 왜 구현했는가

| 단계 | 수행한 작업 | 구현 방법과 이유 |
| --- | --- | --- |
| 1 | 구현 정책 확정 | 입력 방식·JSONL·ID·정렬·초기화 정책을 고정해 이후 구현의 기준으로 삼았다. |
| 2 | 패키지와 CLI | `argparse`와 실행 진입점을 만들고 모델·저장소·서비스·출력 책임을 나눴다. |
| 3 | 모델과 검증 | `dataclass`, 타입 힌트, 공통 검증 함수로 CLI·CSV에 같은 입력 규칙을 적용했다. |
| 4 | 영구 저장 | `yield` 기반 읽기와 정렬 삽입·재작성으로 전체 거래를 메모리에 모으지 않는다. |
| 5 | 카테고리와 추가 | 대화형 재입력과 등록 카테고리 검증으로 잘못된 참조를 저장 전에 막는다. |
| 6 | 목록과 검색 | 정렬된 파일을 제너레이터로 필터링하고 제한 조회는 필요한 건수에서 멈춘다. |
| 7 | 수정과 삭제 | 수정하지 않은 필드를 유지하고, 날짜 변경 시 위치를 옮기며 없는 ID는 거부한다. |
| 8 | 요약과 예산 | 거래를 순회해 수입·지출·카테고리 누계만 유지하고 예산 사용률을 계산한다. |
| 9 | CSV 교환 | 표준 CSV 모듈로 인용·한글을 보존하며 유효 행 처리와 실패 건수를 안내한다. |
| 10 | 공통 오류 처리 | 실제 `main`에 `@handle_errors`를 적용해 원인·힌트·종료 코드를 일관되게 반환한다. |
| 11 | 검증 | 임시 저장 위치, 실제 프로세스 재실행, 쓰기 실패 주입으로 데이터 유지와 원본 보존을 확인한다. |
| 12 | 문서 | 실행법·스키마·명령·예외·복원법과 구현 이유를 이 문서에 정리했다. |
| 13 | 보너스 | ZIP 백업, 반복 거래의 중복 생성 방지, 한글 표 정렬과 원자적 교체를 구현했다. |

주요 코드 위치는 `cli.py`(입출력), `models.py`(데이터), `validators.py`(검증), `repositories.py`(저장소), `storage.py`(안전한 파일 I/O), `services.py`(업무 규칙), `csv_io.py`(교환), `decorators.py`(오류 경계), `formatters.py`(출력)다. `__main__.py`는 CLI 반환값을 실제 프로세스 종료 코드에 전달한다.

## 오류와 종료 코드

스택트레이스 대신 `[오류] 원인`, `[힌트] 해결 방법`으로 안내한다.

| 코드 | 의미 |
| --- | --- |
| `0` | 정상 처리, 빈 조회 결과, 도움말 |
| `1` | 파일·저장 데이터 오류, 없는 거래·규칙 ID, CSV 부분 성공 |
| `2` | 옵션·입력 검증 오류, 미등록 카테고리, 사용 중 카테고리 삭제 거부 |
| `130` | 대화형 입력 EOF 또는 Ctrl+C 취소 |

대화형 입력 오류를 재입력으로 해결해 정상 완료한 경우에는 0을 반환한다.

## 검증

```powershell
python -B -m unittest discover -s tests -v
```

모델·날짜·금액·카테고리·검색, 거래 영구 저장과 정렬, CLI, CSV 왕복·부분 실패, 예산, 반복 거래, 백업 복원을 검증한다. 2,000건 파일의 지연 읽기와 날짜 변경, 쓰기·교체 실패 시 원본 보존도 확인한다. 테스트는 프로젝트 안의 임시 폴더를 쓰며 사용자 `data`를 변경하지 않는다.

**Python 3.13.14에서 테스트 50개가 모두 통과했다.** Python 3.10 구문 호환성도 확인한다. Python 3.10 환경 자체에서의 실행은 별도로 검증하지 않았다.

## 저장 안전성과 성능 범위

재작성·CSV 내보내기는 같은 폴더의 임시 파일에 쓴 뒤 flush·fsync·닫기를 완료하고 `os.replace`로 교체한다. 쓰기 실패 시 원본을 보존하고 임시 파일을 정리한다. ZIP 백업도 완성 후 교체한다.

Windows에서 일시적으로 공유 잠금·접근 거부가 발생하면 파일 교체를 최대 8회, 누적 대기 약 1.4초 범위에서 시도한다. 계속 실패하면 원본을 유지하고 오류를 반환한다.

단일 프로세스 사용을 전제로 한다. 여러 프로세스의 동시 쓰기 잠금과 여러 파일을 한꺼번에 바꾸는 트랜잭션은 제공하지 않는다. CSV 가져오기는 행별 부분 반영이다.

조회와 재작성은 거래를 한 건씩 처리한다. 월별 요약은 카테고리별 누계만 저장하고, 카테고리·예산·반복 규칙은 비교적 작은 설정 데이터로 메모리에 읽는다. 거래 추가·수정·삭제는 파일 순회·재작성 비용이 든다. 가져오기 M건을 순차 삽입하므로 기존 거래 N건에 대해 대략 O(MN + M²)의 처리 비용이 있어 대량 가져오기 성능에는 제한이 있다.
