param(
    [string]$ApiBase = "http://localhost:5000"
)

function Invoke-Json {
    param($Method, $Uri, $Body = $null, $Headers = @{})
    $jsonBody = $null
    if ($Body -ne $null) { $jsonBody = $Body | ConvertTo-Json -Depth 10 }
    try {
        if ($jsonBody) {
            return Invoke-RestMethod -Method $Method -Uri $Uri -Body $jsonBody -ContentType 'application/json' -Headers $Headers -ErrorAction Stop
        } else {
            return Invoke-RestMethod -Method $Method -Uri $Uri -Headers $Headers -ErrorAction Stop
        }
    } catch {
        Write-Error "Request failed: $Method $Uri -> $_"
        throw
    }
}

Write-Host "E2E: Using API base $ApiBase"

# Register / Login student
$student = @{name='E2E Student'; email='e2e_student@example.com'; password='pass'; phone='9999999999'; role='student'}
try { Invoke-Json -Method Post -Uri "$ApiBase/api/register" -Body $student | Out-Null } catch { Write-Host 'Student register may already exist, continuing...' }
$creds = @{email='e2e_student@example.com'; password='pass'}
$login = Invoke-Json -Method Post -Uri "$ApiBase/api/login" -Body $creds
$studentToken = $login.token
$studentUser = $login.user
Write-Host "Student logged in: id=$($studentUser.id)"

# Place order (menu_item_id 4)
# backend expects multiple keys — include camelCase and snake_case variants to be tolerant
$orderReq = @{
    userId = $studentUser.id
    user_id = $studentUser.id
    items = @(
        @{ id = 4; menu_item_id = 4; menuItemId = 4; quantity = 1; price = 10 }
    )
    totalAmount = 10
    total_amount = 10
    payment_method = 'card'
    paymentMethod = 'card'
}
try {
    $order = Invoke-Json -Method Post -Uri "$ApiBase/api/orders" -Body $orderReq -Headers @{ Authorization = "Bearer $studentToken" }
    Write-Host "Order placed: id=$($order.id) qr=$($order.qr_code)"
} catch {
    Write-Error "Order creation failed: $_"
    exit 1
}

# Simulate payment
$payReq = @{payment_status='paid'; transaction_id='TXN-E2E-001'}
$payResp = Invoke-Json -Method Post -Uri "$ApiBase/api/orders/$($order.id)/payment" -Body $payReq -Headers @{ Authorization = "Bearer $studentToken" }
Write-Host "Payment updated: $($payResp.message)"

# Register / Login staff
$staff = @{name='E2E Staff'; email='e2e_staff@example.com'; password='pass'; phone='8888888888'; role='staff'}
try { Invoke-Json -Method Post -Uri "$ApiBase/api/register" -Body $staff | Out-Null } catch { Write-Host 'Staff register may already exist, continuing...' }
$staffCreds = @{email='e2e_staff@example.com'; password='pass'}
$staffLogin = Invoke-Json -Method Post -Uri "$ApiBase/api/login" -Body $staffCreds
$staffToken = $staffLogin.token
Write-Host "Staff logged in: id=$($staffLogin.user.id)"

# Verify QR
$verifyReq = @{qr_code=$order.qr_code; staff_id=$staffLogin.user.id}
$verifyResp = Invoke-Json -Method Post -Uri "$ApiBase/api/staff/verify-qr" -Body $verifyReq -Headers @{ Authorization = "Bearer $staffToken" }
Write-Host "QR verify response: $($verifyResp.message)"

# Final summary JSON
$summary = [PSCustomObject]@{
    student_id = $studentUser.id
    order_id = $order.id
    qr_code = $order.qr_code
    payment_message = $payResp.message
    verify_message = $verifyResp.message
}

$summary | ConvertTo-Json -Depth 5

Write-Host 'E2E script completed.'
