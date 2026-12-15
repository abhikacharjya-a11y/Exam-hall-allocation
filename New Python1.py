from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class Student:
    roll_no: str
    dept: str
    semester: int
    subject_code: str
    special_need: bool = False
    is_absent: bool = False
    is_waiting: bool = False
    allocated_seat: Optional[Tuple[str, int, int]] = None  # (room_no, row_idx, col_idx)
    unallocated_reason: Optional[str] = None


@dataclass
class Room:
    room_no: str
    rows: int
    cols: int
    is_available: bool = True
    grid: List[List[Optional[str]]] = field(init=False)

    def __post_init__(self):
        self.grid = [[None for _ in range(self.cols)] for _ in range(self.rows)]

    def total_seats(self) -> int:
        return self.rows * self.cols


def load_sample_data() -> Tuple[Dict[str, Student], Dict[str, Room]]:
    """Load sample student and room data for testing."""
    students_list = [
        Student("CSE101", "CSE", 4, "CS401", special_need=True),
        Student("ECE102", "ECE", 4, "EC401", special_need=False),
        Student("CSE103", "CSE", 4, "CS401", special_need=False),
        Student("ME104", "ME", 6, "ME601", special_need=True),
        Student("CSE105", "CSE", 4, "CS401", special_need=False),
        Student("ECE106", "ECE", 4, "EC401", special_need=False),
        Student("EE107", "EE", 4, "EE401", special_need=False),
        Student("CSE108", "CSE", 4, "CS402", special_need=False),
        Student("CSE109", "CSE", 4, "CS402", special_need=False, is_waiting=True),
        Student("ECE110", "ECE", 4, "EC401", special_need=False, is_waiting=True),
    ]

    rooms_list = [
        Room("R101", rows=2, cols=3, is_available=True),
        Room("R102", rows=2, cols=2, is_available=True),
    ]

    return {s.roll_no: s for s in students_list}, {r.room_no: r for r in rooms_list}


def get_priority_order(students: Dict[str, Student]) -> List[Student]:
    """Order active students with special_need first, then higher subject demand."""
    active = [s for s in students.values() if not s.is_absent and not s.is_waiting]
    subject_freq: Dict[str, int] = {}
    for s in active:
        subject_freq[s.subject_code] = subject_freq.get(s.subject_code, 0) + 1

    return sorted(
        active,
        key=lambda s: (not s.special_need, -subject_freq[s.subject_code], s.roll_no),
    )


def can_sit_here(
    student: Student, room: Room, row: int, col: int, students: Dict[str, Student]
) -> bool:
    """Check availability, empty seat, and no adjacent same-subject student in the row."""
    if not room.is_available or room.grid[row][col] is not None:
        return False

    if col - 1 >= 0:
        left_roll = room.grid[row][col - 1]
        if left_roll and students[left_roll].subject_code == student.subject_code:
            return False

    if col + 1 < room.cols:
        right_roll = room.grid[row][col + 1]
        if right_roll and students[right_roll].subject_code == student.subject_code:
            return False

    return True


def assign_seat(student: Student, room: Room, row: int, col: int) -> None:
    """Place student in seat and record allocation."""
    room.grid[row][col] = student.roll_no
    student.allocated_seat = (room.room_no, row, col)
    student.unallocated_reason = None


def allocate_minimizing_rooms(
    student: Student, students: Dict[str, Student], rooms: Dict[str, Room], room_order: List[str]
) -> Tuple[bool, str]:
    """Try already-used rooms before opening unused rooms; return (placed, reason)."""
    available = [r_no for r_no in room_order if rooms[r_no].is_available]
    if not available:
        return False, "No available rooms."

    used = [
        r_no
        for r_no in available
        if any(
            rooms[r_no].grid[r][c] is not None
            for r in range(rooms[r_no].rows)
            for c in range(rooms[r_no].cols)
        )
    ]
    unused = [r_no for r_no in available if r_no not in used]

    has_any_occupied = False
    for r_no in used + unused:
        room = rooms[r_no]
        for r in range(room.rows):
            for c in range(room.cols):
                if room.grid[r][c] is not None:
                    has_any_occupied = True
                if can_sit_here(student, room, r, c, students):
                    assign_seat(student, room, r, c)
                    return True, ""

    if not has_any_occupied:
        return False, "All available rooms are full."
    return False, "Vacant seats remain, but adjacent same-subject rule blocks placement."


def run_allocation(students: Dict[str, Student], rooms: Dict[str, Room]) -> List[str]:
    """Run initial allocation across available rooms."""
    room_order = list(rooms.keys())
    for st in get_priority_order(students):
        placed, reason = allocate_minimizing_rooms(st, students, rooms, room_order)
        if not placed:
            st.unallocated_reason = reason
    return room_order


def mark_absent_and_fill(
    roll_no: str, students: Dict[str, Student], rooms: Dict[str, Room]
) -> None:
    """Free an absent student's seat and try placing a waiting student there."""
    st = students.get(roll_no)
    if not st or st.allocated_seat is None:
        return

    st.is_absent = True
    r_no, r_idx, c_idx = st.allocated_seat
    rooms[r_no].grid[r_idx][c_idx] = None
    st.allocated_seat = None

    for cand in students.values():
        if cand.is_waiting and not cand.is_absent and cand.allocated_seat is None:
            if can_sit_here(cand, rooms[r_no], r_idx, c_idx, students):
                assign_seat(cand, rooms[r_no], r_idx, c_idx)
                cand.is_waiting = False
                break


def cancel_room_and_redistribute(
    room_no: str, students: Dict[str, Student], rooms: Dict[str, Room], room_order: List[str]
) -> None:
    """Cancel a room and redistribute its students without disturbing other valid seats."""
    room = rooms.get(room_no)
    if not room:
        return

    room.is_available = False
    displaced: List[Student] = []

    for r in range(room.rows):
        for c in range(room.cols):
            roll = room.grid[r][c]
            if roll is not None:
                st = students[roll]
                st.allocated_seat = None
                displaced.append(st)
            room.grid[r][c] = None

    displaced.sort(key=lambda s: (not s.special_need, s.roll_no))
    for st in displaced:
        placed, reason = allocate_minimizing_rooms(st, students, rooms, room_order)
        if not placed:
            st.unallocated_reason = f"Failed after cancelling {room_no}: {reason}"


def get_seat_counts(rooms: Dict[str, Room]) -> Tuple[int, int]:
    """Return (occupied_seats, vacant_seats) across available rooms."""
    occupied = 0
    total_seats = 0
    for room in rooms.values():
        if not room.is_available:
            continue
        total_seats += room.total_seats()
        for r in range(room.rows):
            for c in range(room.cols):
                if room.grid[r][c] is not None:
                    occupied += 1
    return occupied, total_seats - occupied


def print_expected_outputs(
    heading: str, students: Dict[str, Student], rooms: Dict[str, Room], show_modified: bool = False
) -> None:
    """Print all five expected output sections clearly."""
    print("\n" + "=" * 68)
    print(heading)
    print("=" * 68)

    # 1. Room-wise and seat-wise student allocation
    section_title = (
        "1. Modified Seating Arrangement (Room-wise & Seat-wise)"
        if show_modified
        else "1. Room-wise and Seat-wise Student Allocation"
    )
    print(f"\n[{section_title}]")
    for room in rooms.values():
        status = "Available" if room.is_available else "Cancelled / Unavailable"
        print(f"  Room {room.room_no} ({status}):")
        if not room.is_available:
            print("    - Room cancelled; no active seats.")
            continue
        for r in range(room.rows):
            seats = []
            for c in range(room.cols):
                roll = room.grid[r][c]
                if roll:
                    sub = students[roll].subject_code
                    seats.append(f"Seat {c+1}: {roll} [{sub}]")
                else:
                    seats.append(f"Seat {c+1}: Vacant")
            print(f"    Row {r+1} -> " + " | ".join(seats))

    # 2. Number of occupied and vacant seats
    occupied, vacant = get_seat_counts(rooms)
    print("\n[2. Number of Occupied and Vacant Seats]")
    print(f"  Occupied Seats: {occupied}")
    print(f"  Vacant Seats:   {vacant}")

    # 3. List of unallocated students
    unallocated = [
        s
        for s in students.values()
        if not s.is_absent and not s.is_waiting and s.allocated_seat is None
    ]
    print("\n[3. List of Unallocated Students]")
    if unallocated:
        for s in unallocated:
            print(f"  - {s.roll_no} (Dept: {s.dept}, Sem: {s.semester}, Subject: {s.subject_code})")
    else:
        print("  - None")

    # 4. Reasons behind unsuccessful allocations
    print("\n[4. Reasons Behind Unsuccessful Allocations]")
    if unallocated:
        for s in unallocated:
            print(f"  - {s.roll_no}: {s.unallocated_reason}")
    else:
        print("  - No unsuccessful allocations.")

    # 5. Modified seating arrangement after room cancellation
    print("\n[5. Modified Seating Arrangement After Room Cancellation]")
    if show_modified:
        for room in rooms.values():
            if room.is_available:
                for r in range(room.rows):
                    seats = [
                        f"S{c+1}:{room.grid[r][c] if room.grid[r][c] else 'VACANT'}"
                        for c in range(room.cols)
                    ]
                    print(f"  {room.room_no} - Row {r+1}: " + ", ".join(seats))
            else:
                print(f"  {room.room_no}: CANCELLED")
    else:
        print("  - No room cancellation performed yet.")


def main() -> None:
    students, rooms = load_sample_data()
    room_order = run_allocation(students, rooms)

    # Check outputs before cancellation
    print_expected_outputs("BEFORE ROOM CANCELLATION", students, rooms, show_modified=False)

    # Optional absent test
    mark_absent_and_fill("CSE101", students, rooms)

    # Cancel a room and check modified arrangement + unallocated reasons
    cancel_room_and_redistribute("R102", students, rooms, room_order)
    print_expected_outputs("AFTER ROOM R102 CANCELLATION", students, rooms, show_modified=True)


if __name__ == "__main__":
    main()