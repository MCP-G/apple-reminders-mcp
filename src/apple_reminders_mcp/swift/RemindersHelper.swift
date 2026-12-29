// reminders-helper — read Apple Reminders through EventKit and print JSON.
//
// EventKit sees every list, including lists inside groups, which the Reminders
// scripting dictionary (osascript/JXA) silently leaves out. Read-only: nothing here
// creates, completes or deletes reminders.
//
// Usage: reminders-helper lists
//        reminders-helper reminders [listName] [1|0 includeCompleted]

import EventKit
import Foundation

func fail(_ message: String, code: Int32 = 1) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(code)
}

let args = CommandLine.arguments
let mode = args.count > 1 ? args[1] : "reminders"
let listName = args.count > 2 ? args[2] : ""
let includeCompleted = args.count > 3 && args[3] == "1"

let store = EKEventStore()
let access = DispatchSemaphore(value: 0)
var granted = false
store.requestFullAccessToReminders { ok, _ in
    granted = ok
    access.signal()
}
access.wait()
if !granted {
    fail("Not authorized: allow Reminders access in System Settings → Privacy & Security → Reminders.", code: 3)
}

var calendars = store.calendars(for: .reminder)
if !listName.isEmpty {
    calendars = calendars.filter { $0.title == listName }
    if calendars.isEmpty { fail("Can't get list \"\(listName)\".", code: 4) }
}

let iso = ISO8601DateFormatter()
func isoString(_ date: Date?) -> Any { date.map { iso.string(from: $0) } ?? NSNull() }

// An all-day reminder has a date but no time. Turning it into a UTC timestamp would move it to
// the day before for anyone east of Greenwich, so it stays a plain date.
func dueString(_ due: DateComponents?) -> Any {
    guard let due else { return NSNull() }
    if due.hour == nil, let y = due.year, let m = due.month, let d = due.day {
        return String(format: "%04d-%02d-%02d", y, m, d)
    }
    return isoString(due.date ?? Calendar.current.date(from: due))
}

let fetched = DispatchSemaphore(value: 0)
var all: [EKReminder] = []
store.fetchReminders(matching: store.predicateForReminders(in: calendars)) { items in
    all = items ?? []
    fetched.signal()
}
fetched.wait()

var output: [[String: Any]] = []
if mode == "lists" {
    for cal in store.calendars(for: .reminder) {
        let mine = all.filter { $0.calendar.calendarIdentifier == cal.calendarIdentifier }
        output.append([
            "id": cal.calendarIdentifier,
            "name": cal.title,
            "account": cal.source.title,
            "total": mine.count,
            "open": mine.filter { !$0.isCompleted }.count,
        ])
    }
} else {
    for r in all where includeCompleted || !r.isCompleted {
        output.append([
            "id": r.calendarItemIdentifier,
            "list": r.calendar.title,
            "name": r.title ?? "",
            "body": r.notes ?? "",
            "url": r.url?.absoluteString ?? NSNull(),
            "completed": r.isCompleted,
            "due": dueString(r.dueDateComponents),
            "priority": r.priority,
            "created": isoString(r.creationDate),
            "modified": isoString(r.lastModifiedDate),
            "completed_at": isoString(r.completionDate),
        ])
    }
}

let data = try! JSONSerialization.data(withJSONObject: output, options: [])
FileHandle.standardOutput.write(data)
