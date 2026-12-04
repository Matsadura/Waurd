// One line in the navbar's notification menu
export type NavNotification = {
	id: number;
	text: string;
	href: string;
	unread: boolean;
};

export type NotificationSummary = {
	items: NavNotification[];
	unread: number;
};
